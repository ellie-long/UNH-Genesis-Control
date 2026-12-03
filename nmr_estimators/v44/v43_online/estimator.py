"""V4.3 online estimator: one Genesis publish-stream record in, one V4.3 result out.

Reported output is signed vector polarization P (percent) with its uncertainty split into
noise (data), sweep-to-sweep scatter (data), model/readout (model+alignment) and low-P ambiguity
(degeneracy). Q is a diagnostic (free-Q fit / spin-temperature ratio)."""
import json, time
from collections import deque
import numpy as np
from .inversion import Inverter, q_spin_temperature

MODES = ("Operating", "Phase")
SKIP_FIT_TYPES = {"baseline", "no_nmr"}
RESET_JUMP_PP = 5.0          # sweep-to-sweep P jump that restarts the scatter window


class _ModeState:
    def __init__(self, window):
        self.last = None                      # (P, shift, phase) of last in-domain fit
        self.hist = {"fixedQ": deque(maxlen=window), "freeQ": deque(maxlen=window)}


def _scatter_pp(h):
    """Robust sweep-to-sweep scatter: 1.4826*MAD of residuals about a linear trend over the window."""
    if len(h) < 10:
        return np.nan
    y = np.asarray(h); x = np.arange(len(y))
    r = y - np.polyval(np.polyfit(x, y, 1), x)
    return float(1.4826 * np.median(np.abs(r - np.median(r))))


class V43Online:
    ESTIMATOR = "V4.3"

    def __init__(self, config, readout="auto", ssrf_policy="genesis", phase_sigma="nominal"):
        self.cfg = json.load(open(config)) if isinstance(config, str) else config
        g = self.cfg["grid"]
        self.f = np.linspace(g["f0_mhz"], g["f1_mhz"], g["npts"])
        self.readout, self.ssrf_policy, self.phase_sigma = readout, ssrf_policy, phase_sigma
        self.inv = {m: Inverter(self.f, c["fixed_circuit"], c["params"], c["nphi"], 0.1, c["phase_bound"])
                    for m, c in self.cfg["modes"].items()}
        self.state = {m: _ModeState(self.cfg.get("scatter_window", 31)) for m in self.cfg["modes"]}

    # ---- input checks -------------------------------------------------------------------------------
    def check_grid(self, freqs, n):
        """Genesis axis is centre + span*(i/n - 0.5): first point = f0, step = span/n.
        The calibration grid is f0..f1 inclusive. Accept either convention for the same f0 and span."""
        g = self.cfg["grid"]
        if n != g["npts"]:
            return "GRID_NPTS_MISMATCH"
        if freqs is None or len(freqs) != n:
            return None
        fr = np.asarray(freqs, float)
        span_genesis = (fr[1] - fr[0]) * n
        span_cal = g["f1_mhz"] - g["f0_mhz"]
        if abs(fr[0] - g["f0_mhz"]) > 1e-4 or not (abs(span_genesis - span_cal) < 1e-4 or
                                                     abs(fr[-1] - g["f1_mhz"]) < 1e-4):
            return "GRID_MISMATCH"
        return None

    def classify(self, y):
        if self.readout in MODES:
            return [self.readout], False
        ratio = abs(float(np.mean(y))) / max(float(np.std(y)), 1e-30)
        c = self.cfg["classifier"]
        if ratio >= c["phase_ratio_min"]:
            return ["Phase"], False
        if ratio <= c["operating_ratio_max"]:
            return ["Operating"], False
        return list(MODES), True

    # ---- fitting ------------------------------------------------------------------------------------
    def _fit_mode(self, mode, y):
        c, inv, st = self.cfg["modes"][mode], self.inv[mode], self.state[mode]
        sig = c["sigma_sweep"]
        if st.last is not None:
            P, sh, th = st.last
            starts = [(P + d, a, s) for d in (-0.03, 0.0, 0.03) for a, s in [(th, sh)] + [tuple(b) for b in c["branches"]]]
        else:
            starts = [(P, a, s) for P in np.linspace(-0.6, 0.6, 13) for a, s in c["branches"]]
        best = None
        for P0, th0, sh0 in starts:
            r = inv.fit_fixed_q(y, P0, sh0, th0, sig)
            if best is None or r["qrms"] < best["qrms"]:
                best = r
        gain = best["coefnorm"] / c["coefnorm_ref"]
        best["gain"] = gain
        best["qrms"] /= gain          # residual in units of the gain-scaled sweep noise
        best["sigP"] *= gain
        best["cold_start"] = st.last is None
        return best

    def process(self, msg):
        t0 = time.time()
        raw = msg.get("raw") or []
        y = np.asarray([np.nan if v is None else v for v in raw], float)
        out = dict(type="nmr_ai_result", estimator=self.ESTIMATOR, ts=msg.get("ts"), version=self.cfg["version"], config_id=self.cfg["config_id"],
                   genesis_fit_type=msg.get("fit_type"), genesis_P_fit=msg.get("P_fit"),
                   genesis_Q_fit=msg.get("Q_fit"), genesis_P_area=msg.get("P_area"),
                   abs_scale_status=self.cfg["abs_scale_status"], warnings=[], ok=False)
        if msg.get("fit_type") in SKIP_FIT_TYPES:
            out["warnings"].append("SKIPPED_" + str(msg.get("fit_type")).upper()); return out
        w = self.check_grid(msg.get("freqs_mhz"), len(y))
        if w or not np.all(np.isfinite(y)):
            out["warnings"].append(w or "NONFINITE_RAW"); return out
        modes, ambiguous = self.classify(y)
        modes = [m for m in modes if m in self.cfg["modes"]]
        if not modes:
            out["warnings"].append("NO_CALIBRATION_FOR_MODE"); return out
        fits = {m: self._fit_mode(m, y) for m in modes}
        mode = min(fits, key=lambda m: fits[m]["qrms"])
        r, c, st = fits[mode], self.cfg["modes"][mode], self.state[mode]
        if ambiguous:
            out["warnings"].append("READOUT_MODE_AMBIGUOUS")
        sig_eff = c["sigma_sweep"] * r["gain"]
        fq = self.inv[mode].fit_free_q(y, r["P"], q_spin_temperature(r["P"]), r["shift"], r["phase"], sig_eff)
        Qst = q_spin_temperature(r["P"])
        use_free = (self.ssrf_policy == "always" or
                    (self.ssrf_policy == "genesis" and msg.get("fit_type") == "ssRF"))
        src = "freeQ" if use_free else "fixedQ"
        P = fq["P"] if use_free else r["P"]
        sig_noise = 100 * (fq["sigP"] if use_free else r["sigP"])
        in_domain = r["qrms"] < 3 * c["qrms_ref"]
        if in_domain:
            st.last = (r["P"], r["shift"], r["phase"])
            h = st.hist[src]
            if len(h) >= 3 and abs(100 * P - float(np.median(list(h)[-5:]))) > RESET_JUMP_PP:
                h.clear(); out["warnings"].append("TRACKING_RESET")   # mode switch, baseline->signal, new run
            h.append(100 * P)
        else:
            out["warnings"].append("FIT_RESIDUAL_HIGH")
        scat = _scatter_pp(st.hist[src])
        if not np.isfinite(scat):
            out["warnings"].append("SCATTER_WARMUP"); scat = 0.0
        smod = c["sigma_model_pp"]
        if mode == "Phase" and self.phase_sigma == "conservative" and c.get("sigma_model_conservative_pp"):
            smod = c["sigma_model_conservative_pp"]
        lowp = c["lowP_sigma_pp"] if (c.get("lowP_abs_pct") and abs(100 * P) < c["lowP_abs_pct"]) else 0.0
        if abs(r["phase"]) > 0.98 * c["phase_bound"]:
            out["warnings"].append("SIGNAL_PHASE_AT_BOUND")
        if r["cold_start"]:
            out["warnings"].append("COLD_START")
        out.update(ok=True, readout_mode=mode, readout_auto=self.readout == "auto", gain=r["gain"],
                   P_pct=100 * P, P_V43_pct=100 * P, P_source=src,
                   sigma_total_pp=float(np.sqrt(sig_noise**2 + scat**2 + smod**2 + lowp**2)),
                   sigma_noise_pp=sig_noise, sigma_scatter_pp=scat, sigma_model_pp=smod, sigma_lowP_ambig_pp=lowp,
                   P_fixedQ_pct=100 * r["P"], P_freeQ_pct=100 * fq["P"], Q_freeQ_pct=100 * fq["Q"],
                   Q_ratio_freeQ=fq["Q"] / Qst if Qst > 1e-6 else None,
                   shift_mhz=r["shift"], sig_phase_rad=r["phase"],
                   qrms_fixedQ=r["qrms"], qrms_freeQ=fq["qrms"],
                   t_fit_s=time.time() - t0)
        return out
