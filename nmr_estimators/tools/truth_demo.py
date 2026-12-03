"""Known-truth demo: V4.4 and the UNH AI on simulated UNH sweeps whose P is known exactly.

Sets (simulation only, no real data): demo_sim/sim_randomN.npz (equilibrium sweeps, random circuit setup,
P from -60 % to +70 % including P = 0) and demo_sim/sim_holeburnt.npz (hole-burnt sweeps).
Prints the RMS error of each estimator against the true P and saves a CSV and a plot in runs/."""
import argparse, os, sys, time, warnings
import numpy as np
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "v44"))
from v43_online import listener as VL
from v43_online.v44 import V44Online
from v43_online.estimator import _ModeState
from unh_pol_estimator.estimator import UNHPolarizationEstimator
import unh_pol_estimator

SETS = (("equilibrium", "sim_randomN", ""), ("hole-burnt", "sim_holeburnt", "ssRF"))
FREQS = list(31.7 + 0.4 * (np.arange(451) / 451 - 0.5))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=40, help="sweeps per set and readout mode (V4.4 takes about 0.5 s each)")
    ap.add_argument("--no-plot", action="store_true")
    a = ap.parse_args()
    ai = UNHPolarizationEstimator()
    rows = []
    print(f"UNH AI {unh_pol_estimator.__version__} and V4.4 on simulated sweeps with known P ({a.n} per set and mode)", flush=True)
    for name, fn, tag in SETS:
        z = np.load(os.path.join(HERE, "demo_sim", fn + ".npz"))
        for mm in ("Operating", "Phase"):
            v = V44Online(VL.DEFAULT_CONFIG["v44"], readout=mm)
            P = 100 * z["P_" + mm]
            idx = np.unique(np.linspace(0, len(P) - 1, min(a.n, len(P))).astype(int))
            Y = z["Y_" + mm][idx].astype(float)
            pa = ai.predict(Y, mm, tags=[tag] * len(Y))["P_pct"]
            t0 = time.time()
            for k, (i, y) in enumerate(zip(idx, Y)):
                v.state = {m: _ModeState(v.cfg.get("scatter_window", 31)) for m in v.cfg["modes"]}
                b = v.process(dict(type="fit", ts=str(i), fit_type=tag or "equilibrium", freqs_mhz=FREQS, raw=list(y)))
                pv = b.get("P_pct")
                rows.append((name, mm, int(i), P[i], float(pa[k]), np.nan if pv is None else float(pv)))
            print(f"  {name:11s} {mm:9s} done ({time.time() - t0:.0f} s)", flush=True)
    R = np.array([r[3:] for r in rows])
    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    out = os.path.join(HERE, "runs", f"truth_demo_{stamp}.csv")
    with open(out, "w") as fh:
        fh.write("set,mode,index,P_true_pct,P_AI_pct,P_V44_pct\n")
        for r in rows:
            fh.write("%s,%s,%d,%.4f,%.4f,%.4f\n" % r)
    rms = lambda e: float(np.sqrt(np.nanmean(np.square(e))))
    print("\nRMS error against the true P (percentage points):")
    print(f"  {'set':11s} {'mode':9s} {'n':>4s} {'UNH AI':>8s} {'V4.4':>8s}")
    for name, _, _ in SETS:
        for mm in ("Operating", "Phase"):
            s = np.array([r[0] == name and r[1] == mm for r in rows])
            print(f"  {name:11s} {mm:9s} {s.sum():4d} {rms(R[s, 1] - R[s, 0]):8.2f} {rms(R[s, 2] - R[s, 0]):8.2f}")
    s = np.array([r[0] == "equilibrium" for r in rows]) & (np.abs(R[:, 0]) > 0) & (np.abs(R[:, 0]) <= 5.01)
    if s.any():
        flips = lambda c: int(np.sum(np.sign(R[s, c]) != np.sign(R[s, 0])))
        print(f"\nWrong sign for 0 < |P| <= 5 % ({s.sum()} sweeps): UNH AI {flips(1)}, V4.4 {flips(2)}")
    print(f"\nPer-sweep values: {out}")
    if a.no_plot:
        return
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 2, figsize=(11, 8))
    for r_, (name, _, _) in enumerate(SETS):
        for c_, mm in enumerate(("Operating", "Phase")):
            s = np.array([r[0] == name and r[1] == mm for r in rows])
            x = ax[r_, c_]
            x.axhline(0, color="k", lw=0.8)
            x.plot(R[s, 0], R[s, 2] - R[s, 0], "o", color="tab:red", ms=4, label=f"V4.4 (RMS {rms(R[s, 2] - R[s, 0]):.2f} pp)")
            x.plot(R[s, 0], R[s, 1] - R[s, 0], "o", color="tab:blue", ms=4, label=f"UNH AI (RMS {rms(R[s, 1] - R[s, 0]):.2f} pp)")
            x.set_title(f"{name}, {mm}"); x.set_xlabel("true P (%)"); x.set_ylabel("estimate - true P (pp)"); x.legend(fontsize=8)
    fig.suptitle("Simulated UNH sweeps with known P")
    fig.tight_layout()
    png = out.replace(".csv", ".png"); fig.savefig(png, dpi=110)
    print(f"Plot: {png}")
    plt.show()


if __name__ == "__main__":
    main()
