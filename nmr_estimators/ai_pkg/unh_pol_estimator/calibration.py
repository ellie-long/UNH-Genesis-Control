"""Optional absolute-scale calibration. Without TE the signal scale (eta_L, gain) is degenerate with Q; a TE or any
known-P reference taken in the same setup fixes it. P_cal = k * P, and the eta/gain classes are replaced by the
calibration error."""
import numpy as np


def scale_from_reference(P_ai, P_ref, sigma_ref_pp, sigma_ai_pp):
    """k = P_ref / P_ai from reference sweeps (same setup), inverse-variance weighted. Returns (k, relative 1-sigma of k)."""
    P_ai, P_ref = np.atleast_1d(np.asarray(P_ai, float)), np.atleast_1d(np.asarray(P_ref, float))
    k_i = P_ref / P_ai
    var_i = (k_i ** 2) * ((np.asarray(sigma_ref_pp, float) / P_ref) ** 2 + (np.asarray(sigma_ai_pp, float) / P_ai) ** 2)
    w = 1 / var_i
    k = float(np.sum(w * k_i) / np.sum(w))
    return k, float(np.sqrt(1 / np.sum(w)) / abs(k))


def apply_scale_calibration(result, k, sigma_k_rel):
    """Return a copy of a predict() result with P scaled by k and the scale classes (eta, gain) replaced by sigma_k."""
    r = dict(result)
    r["P_pct"] = k * np.asarray(result["P_pct"], float)
    r["sigma_scale_cal_pp"] = abs(sigma_k_rel) * np.abs(r["P_pct"])
    rest = np.asarray(result["sigma_all_pp"], float) ** 2 - np.asarray(result["sigma_eta_pp"], float) ** 2 - np.asarray(result["sigma_gain_pp"], float) ** 2
    r["sigma_all_pp"] = np.sqrt(np.clip(rest, 0, None) + r["sigma_scale_cal_pp"] ** 2)
    r["sigma_eta_pp"] = np.zeros_like(r["P_pct"]); r["sigma_gain_pp"] = np.zeros_like(r["P_pct"])
    r["scale_calibrated"] = np.ones(len(r["P_pct"]), bool)
    return r
