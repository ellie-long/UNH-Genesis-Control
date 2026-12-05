"""AI v1.9.0 vs V4.5.1 on the PyNMR stream: matched by event timestamp, difference per readout mode, plot compare_pynmr.png."""
import csv, os, sys
import numpy as np


def load(p):
    return {r["ts"]: r for r in csv.DictReader(open(p))} if os.path.exists(p) else {}


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def main(R):
    A, V = load(os.path.join(R, "ai19.csv")), load(os.path.join(R, "v45.csv"))
    G = load(os.path.join(R, "genesis.csv")) or load(os.path.join(R, "genesis_reply.csv"))
    if G:
        print(f"[pynmr] Genesis online fitter: {len(G)} events ({sum(np.isfinite(f(r['P_fit'])) for r in G.values())} with P_fit)")
    ok = lambda r: r.get("ok") == "True"
    print(f"[pynmr] events: AI v1.9.0 {len(A)} ({sum(map(ok, A.values()))} with P), V4.5.1 {len(V)} ({sum(map(ok, V.values()))} with P)")
    flagged = sorted({w for r in list(A.values()) + list(V.values()) if not ok(r) for w in r["warnings"].split(";") if w})
    if flagged:
        print("[pynmr] events without P were flagged:", ", ".join(flagged))
    for name, D in (("AI v1.9.0", A), ("V4.5.1", V)):
        t = np.array([f(r["t_est_ms"]) for r in D.values() if ok(r)])
        if len(t):
            print(f"[pynmr] {name} time per event: median {np.median(t):.1f} ms, p90 {np.percentile(t, 90):.1f} ms")
    speed(R, A, V, G)
    ts = [t for t in A if t in V and ok(A[t]) and ok(V[t])]
    if not ts:
        print("[pynmr] no event has P from both estimators"); return 1
    if G:
        print("mean difference Genesis P_fit - V4.5.1 [pp], mean +- std")
        for m in ("Operating", "Phase"):
            d = np.array([f(G[t]["P_fit"]) - f(V[t]["P_pct"]) for t in ts if t in G and V[t]["readout_mode"] == m])
            d = d[np.isfinite(d)]
            if len(d):
                print(f"  {m:9s} n={len(d):3d}  {d.mean():+.2f} +- {d.std():.2f}")
    print("mean difference AI v1.9.0 - V4.5.1 [pp], mean +- std")
    for m in ("Operating", "Phase"):
        d = np.array([f(A[t]["P_pct"]) - f(V[t]["P_pct"]) for t in ts if V[t]["readout_mode"] == m and A[t]["P_source"] == "AI-1.9.0"])
        if len(d):
            print(f"  {m:9s} n={len(d):3d}  {d.mean():+.2f} +- {d.std():.2f}")
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from datetime import datetime
    def tmin(t):
        try:
            return datetime.strptime(t, "%m/%d/%Y %I:%M:%S %p").timestamp() / 60
        except ValueError:
            return np.nan
    ts = sorted(ts, key=tmin)
    i = np.array([tmin(t) for t in ts]); i = i - np.nanmin(i)
    fig, ax = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True, gridspec_kw=dict(height_ratios=[2, 1]))
    pv, pa = np.array([f(V[t]["P_pct"]) for t in ts]), np.array([f(A[t]["P_pct"]) for t in ts])
    pg = np.array([f(G[t]["P_fit"]) if t in G else np.nan for t in ts])
    ax[0].plot(i, pv, ".", ms=3, color="C1", label="V4.5.1"); ax[0].plot(i, pa, ".", ms=3, color="C0", label="AI v1.9.0")
    if np.isfinite(pg).any():
        ax[0].plot(i, pg, ".", ms=3, color="C2", label="Genesis online fit P_fit")
    ax[0].set_ylabel("P [%]"); ax[0].legend(markerscale=3); ax[0].grid(alpha=0.3)
    ax[0].set_title(f"PyNMR stream: AI v1.9.0, V4.5.1, Genesis online fit ({len(ts)} sweeps)")
    ax[1].plot(i, pa - pv, ".", ms=3, color="C0", label="AI v1.9.0 - V4.5.1")
    if np.isfinite(pg).any():
        ax[1].plot(i, pg - pv, ".", ms=3, color="C2", label="Genesis P_fit - V4.5.1")
    ax[1].axhline(0, color="k", lw=0.5); ax[1].grid(alpha=0.3); ax[1].legend(markerscale=3, fontsize=8)
    ax[1].set_ylabel("difference [pp]"); ax[1].set_xlabel("minutes since first sweep (sweep timestamps)")
    fig.tight_layout(); out = os.path.join(R, "compare_pynmr.png"); fig.savefig(out, dpi=120); print("[pynmr] wrote", out)
    return 0


def speed(R, A, V, G=None):
    """Wall-clock view: events finished vs seconds since the first event arrived, and arrival-to-result latency."""
    D = {"AI v1.9.0": A, "V4.5.1": V}
    if G:
        recv = {t: r["t_recv_unix"] for t, r in A.items()}
        D["Genesis online fit"] = {t: dict(r, t_recv_unix=recv[t], latency_ms=1e3 * (f(r["t_done_unix"]) - f(recv[t])))
                                   for t, r in G.items() if t in recv}
    t0 = min((f(r.get("t_recv_unix")) for d in D.values() for r in d.values()), default=np.nan)
    if not np.isfinite(t0):
        return
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 5))
    tin = np.sort([f(r["t_recv_unix"]) - t0 for r in A.values()])
    ax.plot(tin, np.arange(1, len(tin) + 1), "k:", label="arrived from PyNMR")
    for name, d in D.items():
        done = np.sort([f(r["t_done_unix"]) - t0 for r in d.values()])
        lat = np.array([f(r["latency_ms"]) for r in d.values()])
        if not len(done):
            continue
        print(f"[speed] {name}: all {len(done)} events done {done[-1]:.1f} s after the first arrived "
              f"({len(done) / max(done[-1], 1e-9):.1f} events/s); arrival-to-result latency median {np.median(lat) / 1e3:.2f} s, max {lat.max() / 1e3:.1f} s")
        ax.plot(done, np.arange(1, len(done) + 1), label=f"{name}: done in {done[-1]:.0f} s")
    ax.set_xlabel("wall-clock seconds since the first PyNMR event"); ax.set_ylabel("events with a result")
    ax.set_title("PyNMR stream: how fast each estimator keeps up"); ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout(); out = os.path.join(R, "speed_pynmr.png"); fig.savefig(out, dpi=120); print("[speed] wrote", out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
