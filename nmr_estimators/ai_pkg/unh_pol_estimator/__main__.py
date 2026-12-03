"""CLI: python -m unh_pol_estimator input.npz output.csv [--regress]
input.npz keys: X (n,451) sweeps [V], mode (n,) 'Operating'|'Phase', optional f (451,) MHz, tag (n,), t (n,) seconds, run (n,)."""
import argparse
import numpy as np
import pandas as pd
from . import UNHPolarizationEstimator, quality_score, regress_run


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input"); ap.add_argument("output")
    ap.add_argument("--regress", action="store_true", help="per-run trend regression of in-domain sweeps (needs t)")
    a = ap.parse_args()
    Z = np.load(a.input, allow_pickle=True)
    X, mode = Z["X"], Z["mode"].astype(str)
    n = len(X)
    tag = Z["tag"].astype(str) if "tag" in Z.files else np.array([""] * n)
    t = Z["t"].astype(float) if "t" in Z.files else np.arange(n, dtype=float)
    run = Z["run"].astype(str) if "run" in Z.files else mode
    r = UNHPolarizationEstimator().predict(X, mode, freq_mhz=Z["f"] if "f" in Z.files else None, tags=tag)
    df = pd.DataFrame(r); df.insert(0, "t_s", t); df.insert(0, "tag", tag); df.insert(0, "run", run); df.insert(0, "row", np.arange(n))
    df["quality_score"] = quality_score(X)
    if a.regress:
        cols = ("quality_ok", "robust_weight", "P_regressed", "trend_sd_pp", "P_best")
        acc = {c: np.full(n, np.nan) for c in cols}
        for key, g in df[df.in_domain].groupby(["run", "mode", "tag"]):
            if len(g) < 20:
                continue
            o = regress_run(g.t_s.values, g.P_pct.values, g.quality_score.values, g.sigma_noise_pp.values)
            for c in cols:
                acc[c][g.index.values] = o[c]
        for c in cols:
            df[c] = acc[c]
    df.to_csv(a.output, index=False)
    print(f"wrote {a.output}: {n} sweeps, {int(df.in_domain.sum())} in domain")


if __name__ == "__main__":
    main()
