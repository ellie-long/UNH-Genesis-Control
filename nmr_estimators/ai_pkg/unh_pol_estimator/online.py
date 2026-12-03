"""Genesis publish-stream adapter: one fit record (NDJSON dict) in, one AI result dict out. Read-only; independent of V4.4.

Handles the stream conventions: frequency axis centre + span*(i/n - 0.5) (same samples as 31.5..31.9 MHz inclusive),
no Operating/Phase flag (|mean|/std separates them), and the replay's Phase amplitude gain (VME_GAIN 17.05)."""
import numpy as np

from . import __version__
from .estimator import UNHPolarizationEstimator, CLASSES

F0_MHZ, F1_MHZ, NPTS = 31.5, 31.9, 451
PHASE_RATIO_MIN, OPERATING_RATIO_MAX = 20.0, 2.0
SKIP_FIT_TYPES = {"baseline", "no_nmr"}
# Genesis fit_type / mode values of non-equilibrium (hole-burnt) sweeps
HOLE_BURNT_TYPES = {"ssrf", "hole-burnt", "freq-hopping"}
VME_GAIN = 17.05
# median readout-span coefficients (sweep @ QB) of the gain-1 calibration sweeps; used only to detect a gain-unit change
REF_COEF = {'Operating': [-0.9492, 1.12885, 0.08799], 'Phase': [-5.72197, 0.10939, 0.00186]}
# (gain, accepted range of |coef|/|REF_COEF|): Operating level varies with P and baseline; Phase level is stable to ~1 %
GAIN_WINDOWS = {"Operating": ((1.0, (0.25, 6.0)),), "Phase": ((1.0, (0.7, 1.4)), (VME_GAIN, (0.7 * VME_GAIN, 1.4 * VME_GAIN)))}


def check_grid(freqs, n):
    if n != NPTS:
        return "GRID_NPTS_MISMATCH"
    if freqs is None:
        return None
    fr = np.asarray(freqs, float)
    if len(fr) != n:
        return "GRID_NPTS_MISMATCH"
    span = F1_MHZ - F0_MHZ
    ok_first = abs(fr[0] - F0_MHZ) < 1e-4
    ok_span = abs((fr[1] - fr[0]) * n - span) < 1e-4 or abs(fr[-1] - F1_MHZ) < 1e-4
    return None if ok_first and ok_span else "GRID_MISMATCH"


def classify(y):
    r = abs(float(np.mean(y))) / max(float(np.std(y)), 1e-30)
    if r >= PHASE_RATIO_MIN:
        return "Phase"
    if r <= OPERATING_RATIO_MAX:
        return "Operating"
    return None


class AIOnline:
    ESTIMATOR = f"AI-r4Q+r8+LP2+HB2-{__version__}"

    def __init__(self, readout="auto", estimator=None):
        self.est = estimator or UNHPolarizationEstimator()
        self.readout = readout

    def _gain(self, mode, y):
        QB = self.est.modes[mode]["QB"]
        g = float(np.linalg.norm(y @ QB)) / float(np.linalg.norm(REF_COEF[mode]))
        for gain, (lo, hi) in GAIN_WINDOWS[mode]:
            if lo <= g <= hi:
                return gain, (None if gain == 1.0 else "VME_GAIN_REMOVED")
        return None, "GAIN_MISMATCH"

    def process(self, msg):
        raw = msg.get("raw") or []
        y = np.asarray([np.nan if v is None else v for v in raw], float)
        fit_type = msg.get("fit_type")
        out = dict(type="nmr_ai_result", estimator=self.ESTIMATOR, ts=msg.get("ts"), genesis_fit_type=fit_type,
                   genesis_P_fit=msg.get("P_fit"), genesis_Q_fit=msg.get("Q_fit"), ok=False, warnings=[])
        if fit_type in SKIP_FIT_TYPES:
            out["warnings"].append("SKIPPED_" + str(fit_type).upper())
            return out
        w = check_grid(msg.get("freqs_mhz"), len(y))
        if w or not np.isfinite(y).all():
            out["warnings"].append(w or "NONFINITE_RAW")
            return out
        mode = self.readout if self.readout in ("Operating", "Phase") else classify(y)
        if mode is None:
            out["warnings"].append("READOUT_MODE_AMBIGUOUS")
            return out
        gain, gw = self._gain(mode, y)
        if gw:
            out["warnings"].append(gw)
        if gain is None:
            return out
        hb = {str(fit_type).lower(), str(msg.get("mode")).lower()} & HOLE_BURNT_TYPES
        tag = "ssRF" if hb else ""
        r = self.est.predict(y[None] / gain, mode, tags=[tag])
        out.update(readout_mode=mode, gain_removed=gain, P_pct=float(r["P_pct"][0]), P_qtied_pct=float(r["P_qtied_pct"][0]),
                   P_equilibrium_pct=float(r["P_equilibrium_pct"][0]), P_holeburnt_pct=float(r["P_holeburnt_pct"][0]),
                   model_used=str(r["model_used"][0]), sigma_holeburn_pp=float(r["sigma_holeburn_pp"][0]),
                   alignment_bias_pp=float(r["alignment_bias_pp"][0]), in_domain=bool(r["in_domain"][0]),
                   flag_Q_violation=bool(r["flag_Q_violation"][0]), flag_out_of_range=bool(r["flag_out_of_range"][0]),
                   flag_hole_burnt=bool(r["flag_hole_burnt_tag"][0]))
        for c in CLASSES:
            out[f"sigma_{c}_pp"] = float(r[f"sigma_{c}_pp"][0])
        for k, f in (("flag_Q_violation", "Q_VIOLATION"), ("flag_out_of_range", "OUT_OF_RANGE"), ("flag_hole_burnt", "HOLE_BURNT_MODEL")):
            if out[k]:
                out["warnings"].append(f)
        out["ok"] = out["in_domain"]
        return out
