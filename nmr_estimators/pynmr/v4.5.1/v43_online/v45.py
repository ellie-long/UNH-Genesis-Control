"""V4.5 (development): V4.4 + free spin-temperature Q where Q is identifiable.

  Operating: P from the calibrated circuit with Q free (removes the spin-temperature assumption).
  Phase:     block circuit calibration. The first n_cal in-domain equilibrium Phase sweeps are fitted jointly for the shared
             circuit nuisances (tune, cable, phase slope) with Q = Q(P); afterwards each sweep is fitted with the calibrated
             circuit and Q free. Until calibrated, the V4.4 fixed-Q value is reported (warning V45_CALIBRATING).
  V4.5.1: only sweeps with |P| >= cal_min_abs_P (default 5 %) enter the calibration block; at P ~ 0 the line
  carries no circuit information.
  Assumes the circuit is stable after calibration and the calibration sweeps obey spin temperature (validated in simulation)."""
import numpy as np
from scipy.optimize import least_squares
from .v44 import V44Online
from .inversion import q_spin_temperature as qst


class V45Online(V44Online):
    ESTIMATOR = "V4.5.1"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.v45 = self.cfg.get("v45", dict(n_cal=20, cal_modes=["Phase"], freeq_modes=["Operating"]))
        self.cal = {}; self.buf = {m: [] for m in self.cfg["modes"]}

    def _calibrate(self, mode):
        inv, c = self.inv[mode], self.cfg["modes"][mode]; sig = c["sigma_sweep"]; PB = inv.phase_bound
        Y = [b[0] for b in self.buf[mode]]; p0 = [b[1] for b in self.buf[mode]]; sh0 = np.median([b[2] for b in self.buf[mode]])
        th0 = np.median([b[3] for b in self.buf[mode]]); N = len(Y); sig = sig * np.median([b[4] for b in self.buf[mode]])
        PR = np.array([np.log10(1.02) / np.sqrt(3), .01 / np.sqrt(3), c["nuisance_prior"][2]]); H = np.asarray(c["nuisance_hard"], float)
        res = lambda P, sh, th, n, y: inv._res44((P, qst(P)), sh, th, n, y)[0] / sig
        F = lambda t: np.concatenate([res(t[5 + j], t[0], t[1], t[2:5], Y[j]) for j in range(N)] + [t[2:5] / PR])
        lo = np.r_[sh0 - .05, -PB, -H, -.99 * np.ones(N)]; hi = np.r_[sh0 + .05, PB, H, .99 * np.ones(N)]
        x0 = np.clip(np.r_[sh0, th0, 0, 0, 0, p0], lo + 1e-6, hi - 1e-6)
        r = least_squares(F, x0, bounds=(lo, hi), x_scale=np.r_[.001, .01, 1e-3, 1e-3, 1e-3, .01 * np.ones(N)], diff_step=1e-7, max_nfev=200)
        inv.set_nuis([0, 0, 0])
        self.cal[mode] = dict(n=r.x[2:5], shift=r.x[0], phase=r.x[1], chi2=float(2 * r.cost / (N * len(Y[0]))))

    def _freeq(self, mode, y, P0, sh0, th0, n, gain=1.0):
        inv, c = self.inv[mode], self.cfg["modes"][mode]; sig = c["sigma_sweep"] * gain; PB = inv.phase_bound
        best = None
        for P in (P0, .6, -.6):
            x0 = np.clip([P, qst(P), sh0, th0], [-.98, -.98, sh0 - .049, -PB + 1e-6], [.98, .98, sh0 + .049, PB - 1e-6])
            r = least_squares(lambda t: inv._res44((t[0], t[1]), t[2], t[3], n, y)[0] / sig, x0,
                              bounds=([-.99, -.99, sh0 - .05, -PB], [.99, .99, sh0 + .05, PB]), x_scale=[.01, .01, .001, .01], diff_step=1e-7)
            if best is None or r.cost < best.cost: best = r
        inv.set_nuis([0, 0, 0])
        try: sP = float(np.sqrt(np.linalg.inv(best.jac.T @ best.jac)[0, 0]))
        except np.linalg.LinAlgError: sP = np.nan
        return float(best.x[0]), float(best.x[1]), sP

    def process(self, msg):
        out = super().process(msg)
        if not out.get("ok"):
            return out
        mode = out["readout_mode"]; r = self._last44.get(mode); y = np.asarray(msg["raw"], float)
        P44 = out["P_V44_pct"] / 100; out["estimator"] = self.ESTIMATOR; src = "V44_fixedQ"; P = P44; Q = qst(P44); sP = np.nan
        if r is not None and mode in self.v45["freeq_modes"]:
            P, Q, sP = self._freeq(mode, y, P44, r["shift"], r["phase"], (0, 0, 0), r.get("gain", 1.0)); src = "freeQ_calcircuit"
        elif r is not None and mode in self.v45["cal_modes"]:
            if mode not in self.cal:
                if (msg.get("fit_type") != "ssRF" and "FIT_RESIDUAL_HIGH" not in out["warnings"]
                        and abs(P44) >= self.v45.get("cal_min_abs_P", 0.05)):
                    self.buf[mode].append((y, P44, r["shift"], r["phase"], r.get("gain", 1.0)))
                if len(self.buf[mode]) >= self.v45["n_cal"]:
                    self._calibrate(mode)
                else:
                    out["warnings"].append("V45_CALIBRATING")
            if mode in self.cal:
                k = self.cal[mode]; P, Q, sP = self._freeq(mode, y, P44, r["shift"], r["phase"], k["n"], r.get("gain", 1.0)); src = "freeQ_blockcal"
                out.update(cal_dlog10C=k["n"][0], cal_dcable_frac=k["n"][1], cal_dphase_slope=k["n"][2], cal_chi2=k["chi2"])
        out.update(P_pct=100 * P, P_V45_pct=100 * P, Q_V45=Q, Q_ratio_V45=Q / max(qst(P), 1e-9), P_source=src, version=self.cfg["version"])
        if np.isfinite(sP): out["sigma_noise_pp"] = 100 * sP
        return out
