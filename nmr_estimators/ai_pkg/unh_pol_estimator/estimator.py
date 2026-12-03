"""Frozen UNH d-butanol vector-polarization estimator (no TE, no reference sweep needed).

Trained only on simulated spectra (V4.4 circuit simulator on the UNH 451-bin grid, Q free, the
normal domain). Per sweep it returns signed P [%], a per-class 1-sigma error table taken from joint
simulation replicas, the measured MC-data alignment bias (reported, not subtracted) and domain flags.
Below |P| = 12 % the equilibrium estimate is blended (fully below 8 %, linearly to 0 at 12 %) with a low-|P| 2-seed ensemble trained on
simulated |P| < 15 % only (v1.7.0). Sweeps tagged as hole burning (ssRF) use a separate frozen hole-burnt estimator (mean of a 3-seed network
ensemble), trained only on simulated hole-burnt spectra (known post-burn P); all other sweeps use the
equilibrium network unchanged.
"""
import glob
import hashlib
import json
import os

import numpy as np
import torch

from .model import load_network

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MODES = ("Operating", "Phase")
CLASSES = ("noise", "setup", "eta", "gain", "covariate", "qviol", "all")
# 99th percentile of |primary - Q-tied| on independent simulation with Q = Q(P), per |P| band <15, 15-35, >=35 %
Q_THRESHOLD_PP = {"Operating": (0.25, 1.53, 7.80), "Phase": (0.16, 1.06, 7.66)}
# measured MC-data residual propagated to P by injection [pp]; reported, not subtracted
ALIGNMENT_BIAS_PP = {"Operating": -0.02, "Phase": -0.53}
ALIGNMENT_BIAS_HOLEBURNT_PP = {"Operating": -0.45, "Phase": -0.94}
P_RANGE_PCT = (-80.0, 100.0)
# low-|P| network weight: 1 for |P| < 8 %, linear to 0 at 12 %
LOWP_GATE_PCT = (8.0, 12.0)
FREQ_ATOL_MHZ = 1e-6


def verify_manifest(data_dir=DATA_DIR):
    man = json.load(open(os.path.join(data_dir, "MANIFEST.json")))
    for name, digest in man["sha256"].items():
        with open(os.path.join(data_dir, name), "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() != digest:
                raise RuntimeError(f"frozen file changed: {name}")
    return man


class UNHPolarizationEstimator:
    def __init__(self, data_dir=DATA_DIR, verify=True, threads=None):
        if verify:
            self.manifest = verify_manifest(data_dir)
        if threads:
            torch.set_num_threads(threads)
        self.sigma = json.load(open(os.path.join(data_dir, "class_sigma.json")))
        self.sigma_hb = json.load(open(os.path.join(data_dir, "class_sigma_holeburnt.json")))
        bc = os.path.join(data_dir, "bias_curve.json")
        self.bias_curve = json.load(open(bc)) if os.path.exists(bc) else {}
        self.modes = {}
        for mm in MODES:
            r = np.load(os.path.join(data_dir, f"readout_{mm}.npz"))
            self.modes[mm] = dict(
                freq=r["freq_mhz"], QB=r["QB"], s1=float(r["s1"]),
                primary=load_network(os.path.join(data_dir, f"primary_{mm}.pt")),
                qtied=load_network(os.path.join(data_dir, f"qtied_{mm}.pt")),
                blend=[load_network(p) for p in sorted(glob.glob(os.path.join(data_dir, f"primary_{mm}_r8s*.pt")))],
                holeburnt=[load_network(os.path.join(data_dir, f"holeburnt_{mm}_s{k}.pt")) for k in (1, 2, 3)],
                lowp=[load_network(p) for p in sorted(glob.glob(os.path.join(data_dir, f"lowp_{mm}_s*.pt")))])

    def frequency_grid(self, mode):
        return self.modes[mode]["freq"].copy()

    def _features(self, mm, X):
        c = self.modes[mm]
        R = (X - (X @ c["QB"]) @ c["QB"].T) / c["s1"] / 100
        return np.stack([R, R], 1).astype(np.float32)

    @staticmethod
    def _run(net, F):
        m, ck = net
        x = torch.from_numpy((F - ck["mean"].numpy()) / ck["std"].numpy())
        with torch.inference_mode():
            out = [m(x[k:k + 2048]).numpy()[:, 0] for k in range(0, len(x), 2048)]
        return np.concatenate(out).astype(float) * ck["tsc"] * 100

    def predict(self, X, mode, freq_mhz=None, tags=None):
        """X: (n, 451) raw Q-meter sweeps [V]; mode: 'Operating' | 'Phase' (scalar or per-sweep array);
        freq_mhz: grid of X (checked against the training grid); tags: optional per-sweep strings ('ssRF' marks hole burning and selects the hole-burnt network)."""
        X = np.atleast_2d(np.asarray(X, float))
        n = len(X)
        modes = np.broadcast_to(np.asarray(mode, dtype=object), (n,))
        tags = np.asarray([""] * n if tags is None else tags, dtype=str)
        if not np.isfinite(X).all():
            raise ValueError("non-finite values in X")
        hb = np.char.find(np.char.lower(tags), "ssrf") >= 0
        out = {k: np.full(n, np.nan) for k in ("P_pct", "P_equilibrium_pct", "P_equilibrium_raw_pct", "P_holeburnt_pct", "P_qtied_pct", "P_lowp_pct", "alignment_bias_pp")}
        out.update({f"sigma_{c}_pp": np.full(n, np.nan) for c in CLASSES + ("holeburn",)})
        for mm in set(modes):
            if mm not in self.modes:
                raise ValueError(f"unknown mode {mm!r}; expected one of {MODES}")
            g = self.modes[mm]["freq"]
            if X.shape[1] != len(g):
                raise ValueError(f"{mm}: X has {X.shape[1]} bins, estimator grid has {len(g)}")
            if freq_mhz is not None and not np.allclose(np.asarray(freq_mhz, float), g, rtol=0, atol=FREQ_ATOL_MHZ):
                raise ValueError(f"{mm}: frequency grid differs from the training grid {g[0]:.4f}-{g[-1]:.4f} MHz")
            i = np.flatnonzero(modes == mm)
            F = self._features(mm, X[i])
            pe = self._run(self.modes[mm]["primary"], F)
            if self.modes[mm]["blend"]:
                pe = 0.5 * pe + 0.5 * np.mean([self._run(n, F) for n in self.modes[mm]["blend"]], 0)
            out["P_equilibrium_raw_pct"][i] = pe
            if mm in self.bias_curve:
                bc = self.bias_curve[mm]
                pe = pe + np.interp(pe, bc["p_ai_pct"], bc["correction_pp"])
            if self.modes[mm]["lowp"]:
                w = np.clip((LOWP_GATE_PCT[1] - np.abs(pe)) / (LOWP_GATE_PCT[1] - LOWP_GATE_PCT[0]), 0, 1)
                pl = np.mean([self._run(net, F) for net in self.modes[mm]["lowp"]], 0)
                out["P_lowp_pct"][i] = pl
                pe = w * pl + (1 - w) * pe
            ph = np.mean([self._run(net, F) for net in self.modes[mm]["holeburnt"]], 0)
            h = hb[i]
            p = np.where(h, ph, pe)
            out["P_pct"][i], out["P_equilibrium_pct"][i], out["P_holeburnt_pct"][i] = p, pe, ph
            out["P_qtied_pct"][i] = self._run(self.modes[mm]["qtied"], F)
            for sel, tab in ((~h, self.sigma[mm]), (h, self.sigma_hb[mm])):
                edges = np.array(tab["edges"])
                b = np.clip(np.searchsorted(edges, np.abs(p[sel]), side="right") - 1, 0, len(edges) - 2)
                for c in CLASSES + ("holeburn",):
                    out[f"sigma_{c}_pp"][i[sel]] = np.array(tab[c])[b] if c in tab else 0.0
            out["alignment_bias_pp"][i] = np.where(h, ALIGNMENT_BIAS_HOLEBURNT_PP[mm], ALIGNMENT_BIAS_PP[mm])
        p = out["P_pct"]
        pe = out["P_equilibrium_raw_pct"]
        out["flag_out_of_range"] = (p > P_RANGE_PCT[1]) | (p < P_RANGE_PCT[0])
        thr = np.array([Q_THRESHOLD_PP[m][0 if abs(v) < 15 else 1 if abs(v) < 35 else 2] for m, v in zip(modes, pe)])
        out["flag_Q_violation"] = np.abs(pe - out["P_qtied_pct"]) > thr
        out["flag_hole_burnt_tag"] = hb
        out["model_used"] = np.where(hb, "holeburnt", "equilibrium")
        out["in_domain"] = ~out["flag_out_of_range"]
        out["mode"] = np.asarray(modes, dtype=str)
        return out
