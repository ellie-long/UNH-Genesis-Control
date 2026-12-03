"""Blind-mode estimator for the UVA tutorial-physics data (raw sweeps, no TE, no external reference).

Per run: self-reference from the run-start sweeps -> fit-hypothesis classifier pooled over the run -> five per-fit
P networks -> posterior-weighted P and the spread between hypotheses. Trained only on tutorial simulation.

    python -m unh_pol_estimator.blind blind.npz out.csv          # keys: signals (n,500), frequency_mhz, optional run
"""
import argparse, os
import numpy as np
import torch
import torch.nn as nn

from .estimator import DATA_DIR, verify_manifest
from .model import ExtraLayerPolarizationDNN

BLIND_DIR = os.path.join(DATA_DIR, "blind")
NFIT, NREF, CONF, FREQ_ATOL_MHZ = 5, 16, 0.9, 1e-6


def self_reference(X, nref=NREF):
    from scipy.stats import trim_mean
    return trim_mean(np.asarray(X, float)[:nref], 0.125, axis=0)


class BlindPolarizationEstimator:
    def __init__(self, verify=True, threads=None):
        if verify:
            verify_manifest()
        if threads:
            torch.set_num_threads(threads)
        self.freq = np.load(os.path.join(BLIND_DIR, "grid.npz"))["frequency_mhz"]
        nb = len(self.freq)
        self.fits = []
        for k in range(NFIT):
            ck = torch.load(os.path.join(BLIND_DIR, f"fit{k}.pt"), weights_only=False, map_location="cpu")
            if ck["arch"] != "dnn_extra" or ck["feat"] != "res":
                raise RuntimeError(f"fit{k}: unexpected checkpoint")
            m = ExtraLayerPolarizationDNN(nb); m.load_state_dict(ck["state"]); m.eval()
            self.fits.append((ck, m))
        c = torch.load(os.path.join(BLIND_DIR, "classifier.pt"), weights_only=False, map_location="cpu")
        net = nn.Sequential(nn.Linear(2 * nb, 512), nn.GELU(), nn.Linear(512, 256), nn.GELU(), nn.Linear(256, NFIT))
        net.load_state_dict(c["state"]); net.eval()
        self.cls = (c, net)

    @staticmethod
    def _run(ck, m, F):
        x = ((F - ck["mean"]) / ck["std"]).astype(np.float32)
        with torch.inference_mode():
            return np.concatenate([m(torch.from_numpy(x[i:i + 4096])).numpy().reshape(-1) for i in range(0, len(x), 4096)]) * ck["tsc"]

    def predict_run(self, X, R=None, freq_mhz=None, nref=NREF, conf=CONF):
        """X: (n, 500) raw sweeps of ONE run in time order. R: reference sweep (default: self-reference of the first nref)."""
        X = np.atleast_2d(np.asarray(X, float))
        if X.shape[1] != len(self.freq):
            raise ValueError(f"X has {X.shape[1]} bins, blind estimator grid has {len(self.freq)}")
        if freq_mhz is not None and not np.allclose(np.asarray(freq_mhz, float), self.freq, rtol=0, atol=FREQ_ATOL_MHZ):
            raise ValueError(f"frequency grid differs from the training grid {self.freq[0]:.4f}-{self.freq[-1]:.4f} MHz")
        R = self_reference(X, nref) if R is None else np.asarray(R, float)
        res = X - np.broadcast_to(R, X.shape)
        F = np.stack([res, res], 1).astype(np.float32)
        c, net = self.cls
        Fc = ((F.reshape(len(X), -1) - c["mu"]) / c["sd"]).astype(np.float32)
        with torch.inference_mode():
            lp = torch.log_softmax(net(torch.from_numpy(Fc)), 1).numpy()
        sel = np.exp(lp).max(1) >= conf
        if sel.sum() < 5:
            sel[:] = True
        L = lp[sel].sum(0); w = np.exp(L - L.max()); w /= w.sum()
        Pk = np.stack([self._run(ck, m, F) for ck, m in self.fits], 1) * 100
        Pm = Pk @ w
        return dict(P_pct=Pm, P_hyp_spread_pp=np.sqrt(((Pk - Pm[:, None]) ** 2) @ w), P_fit_pct=Pk,
                    posterior=w, n_confident=int(sel.sum()), map_fit=int(w.argmax()))


def main(argv=None):
    import pandas as pd
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input"); ap.add_argument("output")
    ap.add_argument("--run-length", type=int, default=1000, help="sweeps per run when the file has no 'run' key")
    a = ap.parse_args(argv)
    Z = np.load(a.input, allow_pickle=True)
    S = Z["signals"].astype(float); n = len(S)
    run = Z["run"] if "run" in Z.files else np.arange(n) // a.run_length + 1
    est = BlindPolarizationEstimator(); rows = []
    for r in pd.unique(run):
        s = np.flatnonzero(run == r)
        o = est.predict_run(S[s], freq_mhz=Z["frequency_mhz"] if "frequency_mhz" in Z.files else None)
        d = pd.DataFrame(o["P_fit_pct"], columns=[f"P_fit{k}_pct" for k in range(NFIT)])
        d.insert(0, "event", np.arange(len(s))); d.insert(0, "run", r)
        d["P_pct"] = o["P_pct"]; d["P_hyp_spread_pp"] = o["P_hyp_spread_pp"]; d["map_fit"] = o["map_fit"]
        rows.append(d)
        print(f"run {r}: {len(s)} sweeps, fit {o['map_fit']} (posterior {o['posterior'].max():.3f}), last P = {o['P_pct'][-1]:.2f} %")
    pd.concat(rows).to_csv(a.output, index=False)


if __name__ == "__main__":
    main()
