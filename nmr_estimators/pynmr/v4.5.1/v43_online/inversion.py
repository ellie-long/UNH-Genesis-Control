"""Per-sweep V4.3 inversion on a fixed calibration (same equations as the offline UNH production fits).

Fixed-Q: transition weights from the spin-temperature relation Q(P). Free-Q: P and Q fitted independently
(used for ssRF / hole-burnt sweeps and as the spin-temperature diagnostic). The circuit response, its
in-phase/quadrature gains and a DC offset are solved linearly at every step, so the overall readout gain
does not change P."""
import numpy as np
from scipy.optimize import least_squares
from .model.fastmodel import Model


def q_spin_temperature(P):
    return 3 * P**2 / (2 + np.sqrt(4 - 3 * P**2))


class _ModelPQ(Model):
    def chi(self, PQ, shift=0.0, scale=1.0):
        if np.ndim(PQ) == 0:
            return super().chi(PQ, shift, scale)
        P, Q = PQ
        wp, wm = (P + Q) / 2, (P - Q) / 2
        pos = (self.f - shift - self.grid[0]) / self.fine_step
        i = np.clip(pos.astype(int), 0, len(self.grid) - 2)
        t = pos - i
        kp = self.Kp[i] * (1 - t) + self.Kp[i + 1] * t
        km = self.Km[i] * (1 - t) + self.Km[i + 1] * t
        return scale * (wp * kp + wm * km)


class Inverter:
    def __init__(self, f, fixed_circuit, params, nphi=64, dx=0.1, phase_bound=0.6):
        self.m = _ModelPQ(f, fixed_circuit, params, nphi, dx)
        self.kw = dict(phase_slope=params["phase_slope_rad_per_mhz"],
                       phase_curv=params["phase_curvature_rad_per_mhz2"])
        self.u0 = self.m.u(None, **self.kw)
        self.phase_bound = float(phase_bound)

    def basis(self, w, shift, phase):
        u = self.u0 + (self.m.u(w, shift, **self.kw) - self.u0) * np.exp(1j * phase)
        return np.column_stack([u.real, u.imag, np.ones_like(u.real)])

    def _solve(self, w, shift, phase, y):
        B = self.basis(w, shift, phase)
        with np.errstate(all="ignore"):   # spurious FP flags from macOS Accelerate matmul
            co = np.linalg.lstsq(B, y, rcond=None)[0]
            return B @ co - y, co

    def fit_fixed_q(self, y, P0, sh0, th0, sig):
        """Returns dict(P, shift, phase, qrms, sigP, coefnorm). qrms is RMS residual / sig."""
        b = self.phase_bound
        r = least_squares(lambda t: self._solve(t[0], t[1], t[2], y)[0],
                          [np.clip(P0, -.98, .98), sh0, th0],
                          bounds=([-.99, sh0 - .05, -b], [.99, sh0 + .05, b]),
                          x_scale=[.01, .001, .01], diff_step=1e-7, xtol=1e-12, ftol=1e-12)
        try:
            sP = float(np.sqrt(np.linalg.inv(r.jac.T @ r.jac)[0, 0])) * sig
        except np.linalg.LinAlgError:
            sP = np.nan
        co = self._solve(r.x[0], r.x[1], r.x[2], y)[1]
        return dict(P=float(r.x[0]), shift=float(r.x[1]), phase=float(r.x[2]),
                    qrms=float(np.sqrt(np.mean(r.fun**2)) / sig), sigP=sP,
                    coefnorm=float(np.hypot(co[0], co[1])))

    def fit_free_q(self, y, P0, Q0, sh0, th0, sig):
        """Returns dict(P, Q, shift, phase, qrms, sigP, sigQ, rhoPQ)."""
        b = self.phase_bound
        r = least_squares(lambda t: self._solve((t[0], t[1]), t[2], t[3], y)[0],
                          [P0, Q0, sh0, th0],
                          bounds=([-.99, -.99, sh0 - .05, -b], [.99, .99, sh0 + .05, b]),
                          x_scale=[.01, .01, .001, .01], diff_step=1e-7, xtol=1e-12, ftol=1e-12)
        try:
            C = np.linalg.inv(r.jac.T @ r.jac) * sig**2
            sP, sQ = float(np.sqrt(C[0, 0])), float(np.sqrt(C[1, 1]))
            rho = float(C[0, 1] / (sP * sQ))
        except np.linalg.LinAlgError:
            sP = sQ = rho = np.nan
        return dict(P=float(r.x[0]), Q=float(r.x[1]), shift=float(r.x[2]), phase=float(r.x[3]),
                    qrms=float(np.sqrt(np.mean(r.fun**2)) / sig), sigP=sP, sigQ=sQ, rhoPQ=rho)
