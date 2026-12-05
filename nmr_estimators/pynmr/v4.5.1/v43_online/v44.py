"""V4.4 estimator: V4.3 physics + physical domains, shared lineshape, circuit diagnostic, spin-temperature systematic.

Changes relative to V4.3
  1. One shared physical d-butanol two-site lineshape for both readout modes (O-D fraction bounded near 1/10,
     O-D splitting ratio 1.15-1.45, separate O-D broadening, Gaussian inhomogeneous convolution).
  2. Circuit-drift diagnostic: each sweep is refitted with circuit nuisances (tune, cable, phase slope; prior = measured
     fluctuation, hard bounds = extended domain). P itself uses the calibrated circuit; drift enters the covariance.
  3. Wider multistart (both signs, |P0| up to 0.6), chosen by residual.
  4. Spin-temperature violation reported as an explicit model-driven systematic (sigma_qviol_pp)."""
import numpy as np
from dataclasses import replace
from scipy.optimize import least_squares
from scipy.ndimage import gaussian_filter1d
from .inversion import Inverter, _ModelPQ, q_spin_temperature
from .model.lineshape import powder_complex
from .estimator import V43Online

# Domain table: normal training / extended half-widths (fractional unless noted)
DOMAINS = {
    "C_knob":   dict(nominal="C* (tuned)", normal=0.02, extended=0.05),
    "U_V":      dict(nominal=0.5, normal=0.01, extended=0.05),
    "cable":    dict(nominal="n lambda/2", normal=0.01, extended=0.05),
    "eta_L":    dict(nominal=0.30, normal=0.02, extended=0.10),
    "C_stray_pF": dict(nominal=5.0, normal=(4.5, 5.5), extended=(2.0, 10.0)),
    "phi0_deg": dict(nominal=0.0, normal=2.0, extended=10.0),
    "L0_nH":    dict(nominal=50.0, normal=(49.0, 51.0), extended=(45.0, 55.0)),
    "V_DC_mV":  dict(nominal="V*_DC", normal=1.0, extended=10.0),
}


class SharedModelPQ(_ModelPQ):
    def set_material(self, p):
        self.p.update(p); p = self.p
        df = self.f[1] - self.f[0]; self.fine_step = df * self.dx
        self.grid = np.arange(self.f[0] - 0.2, self.f[-1] + 0.2, self.fine_step)
        x = self.grid - p["center_mhz"]; s = p["split_mhz"]; so = s * p["od_split_ratio"]
        hw = s * p["g"]; hwo = hw * p.get("g_od_ratio", 1.0)
        amp = 10**p["log10_signal_scale_cgs"] * s
        f1 = (1 - p["od_fraction"]) / s; f2 = p["od_fraction"] / so
        K = []
        for eps in (1, -1):
            k = amp * (f1 * powder_complex(x / s, eps, p["eta"], hw / s, self.nphi)
                       + f2 * powder_complex(x / so, eps, p["eta_od"], hwo / so, self.nphi))
            sg = p.get("gauss_mhz", 0.0) / self.fine_step
            if sg > 0.3:
                k = gaussian_filter1d(k.real, sg) + 1j * gaussian_filter1d(k.imag, sg)
            K.append(k)
        self.Kp, self.Km = K


class Inverter44(Inverter):
    """Fit t = [P, shift, phase, dlog10C, dcable/cable, dphase_slope]."""
    def __init__(self, f, fixed_circuit, params, nphi=64, dx=0.1, phase_bound=0.6, prior=None, hard=None):
        super().__init__(f, fixed_circuit, params, nphi, dx, phase_bound)
        self.m = SharedModelPQ(f, fixed_circuit, params, nphi, dx)
        self.u0 = self.m.u(None, **self.kw)
        self.l10 = params["log10_tune_capacitance_pf"]; self.cab = self.m.c0.cable_length_m; self.ps = self.kw["phase_slope"]
        self.prior = np.asarray(prior if prior is not None else [0.0011, 0.0005, 0.0045], float)
        self.hard = np.asarray(hard if hard is not None else [np.log10(1.05), 0.05, 0.2], float)

    def set_nuis(self, n):
        self.m.set_tune(self.l10 + n[0]); self.m.c = replace(self.m.c, cable_length_m=self.cab * (1 + n[1]))
        return dict(self.kw, phase_slope=self.ps + n[2])

    def _res44(self, w, shift, phase, n, y):
        kw = self.set_nuis(n); u0 = self.m.u(None, **kw)
        u = u0 + (self.m.u(w, shift, **kw) - u0) * np.exp(1j * phase)
        B = np.column_stack([u.real, u.imag, np.ones_like(u.real)])
        with np.errstate(all="ignore"):   # spurious FP flags from macOS Accelerate matmul
            co = np.linalg.lstsq(B, y, rcond=None)[0]
            return B @ co - y, co

    def fit44(self, y, P0, sh0, th0, sig):
        b = self.phase_bound
        fun = lambda t: np.concatenate([self._res44(t[0], t[1], t[2], t[3:6], y)[0] / sig, t[3:6] / self.prior])
        r = least_squares(fun, [np.clip(P0, -.98, .98), sh0, th0, 0, 0, 0],
                          bounds=([-.99, sh0 - .05, -b, *-self.hard], [.99, sh0 + .05, b, *self.hard]),
                          x_scale=[.01, .001, .01, 1e-3, 1e-3, 1e-3], diff_step=1e-7)
        try:
            sP = float(np.sqrt(np.linalg.inv(r.jac.T @ r.jac)[0, 0]))
        except np.linalg.LinAlgError:
            sP = np.nan
        n = len(y); co = self._res44(r.x[0], r.x[1], r.x[2], r.x[3:6], y)[1]
        self.set_nuis([0, 0, 0])
        return dict(P=float(r.x[0]), shift=float(r.x[1]), phase=float(r.x[2]), nuis=r.x[3:6].tolist(),
                    qrms=float(np.sqrt(np.mean(r.fun[:n]**2))), sigP=sP, cost=float(r.cost),
                    coefnorm=float(np.hypot(co[0], co[1])))


class V44Online(V43Online):
    ESTIMATOR = "V4.4"
    STARTS = (0.6, -0.6, 0.3, -0.3)

    def __init__(self, config, **kw):
        super().__init__(config, **kw)
        self.inv = {m: Inverter44(self.f, c["fixed_circuit"], c["params"], c["nphi"], 0.1, c["phase_bound"],
                                  prior=c.get("nuisance_prior"), hard=c.get("nuisance_hard"))
                    for m, c in self.cfg["modes"].items()}
        self._last44 = {}

    def _fit_mode(self, mode, y):
        """Primary P: calibrated (fixed) circuit, shared lineshape, V4.3 starts plus |P0| = 0.3, 0.6 of both signs.
        Diagnostic: the same sweep refitted with free circuit nuisances (P_circfree); not used for P because on real
        buildup data the nuisances absorb non-circuit mismatch (non-linear against P_area)."""
        c, inv, st = self.cfg["modes"][mode], self.inv[mode], self.state[mode]
        sig = c["sigma_sweep"]
        best = V43Online._fit_mode(self, mode, y)
        th, sh = best["phase"], best["shift"]
        a, s = min(c["branches"], key=lambda b: abs(b[0] - th))
        raw = best["qrms"] * best["gain"]
        for P0 in self.STARTS:
            for th0, sh0 in {(th, sh), (a, s)}:
                r = inv.fit_fixed_q(y, P0, sh0, th0, sig)
                if r["qrms"] < raw - 1e-6:
                    g = r["coefnorm"] / c["coefnorm_ref"]
                    r.update(gain=g, cold_start=best["cold_start"]); r["qrms"] /= g; r["sigP"] *= g
                    best, raw = r, r["qrms"] * g
        d = inv.fit44(y, best["P"], best["shift"], best["phase"], sig)
        best.update(P_circfree=d["P"], nuis=d["nuis"], qrms_circfree=d["qrms"] / best["gain"])
        self._last44[mode] = best
        return best

    def process(self, msg):
        self._last44 = {}
        out = super().process(msg)
        if out.get("ok"):
            c = self.cfg["modes"][out["readout_mode"]]
            sq = c.get("sigma_qviol_pp", 0.0)
            out["version"] = self.cfg["version"]
            out["sigma_qviol_pp"] = sq
            out["sigma_total_pp"] = float(np.sqrt(out["sigma_total_pp"]**2 + sq**2))
            out["P_V44_pct"] = out.pop("P_V43_pct")
            r = self._last44.get(out["readout_mode"])
            if r is not None:
                dP = 100 * (r["P_circfree"] - r["P"])
                out.update(nuis_dlog10C=r["nuis"][0], nuis_dcable_frac=r["nuis"][1], nuis_dphase_slope=r["nuis"][2],
                           P_circfree_pct=100 * r["P_circfree"], dP_circ_pp=dP, qrms_circfree=r["qrms_circfree"])
                if abs(dP) > c.get("dP_circ_flag_pp", 1.0):
                    out["warnings"].append("CIRCUIT_OR_Q_DEGENERACY")
        return out
