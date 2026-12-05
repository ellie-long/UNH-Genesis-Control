"""Live plot of the V4.3 listener output stream (loopback NDJSON, default 127.0.0.1:8790).

    python tools/live_plot.py            # window updates as sweeps arrive
    python tools/live_plot.py --reference demo/data/main_results.csv   # also overlay UNH recorded P_fit

Two P_fit curves can appear: "Genesis replay P_fit" is what the Genesis fitter computes now, live, with its
current constants; "UNH recorded P_fit" is the value UNH recorded on the night (main_results.csv), which is the
one the V4.3 analysis note compares against.
    python tools/live_plot.py --save out.png --exit-after 60   # headless snapshot
"""
import argparse, json, socket, threading, time
from datetime import datetime

import matplotlib
import numpy as np


def reader(host, port, rows, lock, state):
    while True:
        try:
            s = socket.create_connection((host, port), timeout=2)
            break
        except OSError:
            state["status"] = f"waiting for V4.3 listener on {host}:{port} ..."
            time.sleep(1)
    s.settimeout(None)
    state["status"] = "connected"
    for line in s.makefile("r"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not r.get("ok") or r.get("P_pct", r.get("P_V43_pct")) is None:
            continue
        with lock:
            rows.append(r)
    state["status"] = "V4.3 stream closed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--reference", default=None, help="CSV with timestamp,P_fit (UNH recorded values) to overlay")
    ap.add_argument("--save", default=None, help="write a PNG (each refresh) instead of only showing a window")
    ap.add_argument("--exit-after", type=float, default=0, help="close after N s (headless tests)")
    a = ap.parse_args()
    if a.save and a.exit_after:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation
    if not a.save and matplotlib.get_backend().lower() in ("agg", "pdf", "svg", "ps", "template"):
        a.save = "demo/output/live_plot.png"
        print(f"[live_plot] no GUI backend for matplotlib here; writing {a.save} every refresh instead "
              "(install tkinter, e.g. `brew install python-tk` or `apt install python3-tk`, for a window)", flush=True)
        a.exit_after = a.exit_after or 24 * 3600

    ref = {}
    if a.reference:
        import csv
        with open(a.reference) as fh:
            for r in csv.DictReader(fh):
                try:
                    ref[r["timestamp"]] = float(r["P_fit"])
                except (KeyError, ValueError):
                    pass
    rows, lock, state = [], threading.Lock(), {"status": "starting"}
    threading.Thread(target=reader, args=(a.host, a.port, rows, lock, state), daemon=True).start()

    fig, (ax, axd) = plt.subplots(2, 1, figsize=(11, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
    fig.canvas.manager.set_window_title("V4.3/V4.4 live (reading Genesis stream, read-only)")
    colors = {"Operating": "tab:blue", "Phase": "tab:orange"}
    t0 = [None]

    def draw(_=None):
        with lock:
            rs = list(rows)
        ax.clear(); axd.clear()
        if rs:
            t = np.array([datetime.strptime(r["ts"], "%m/%d/%Y %I:%M:%S %p").timestamp() for r in rs])
            if t0[0] is None:
                t0[0] = t[0]
            t = (t - t0[0]) / 60.0
            P = np.array([r.get("P_pct", r.get("P_V43_pct")) for r in rs], float)
            S = np.array([r["sigma_total_pp"] or np.nan for r in rs], float)
            G = np.array([np.nan if r.get("genesis_P_fit") is None else r["genesis_P_fit"] for r in rs], float)
            M = np.array([r["readout_mode"] for r in rs])
            R = np.array([ref.get(r["ts"], np.nan) for r in rs], float)
            D, dlab = (R, "UNH recorded P_fit") if ref else (G, "Genesis replay P_fit")
            for m, c in colors.items():
                k = M == m
                if k.any():
                    ax.fill_between(t[k], P[k] - S[k], P[k] + S[k], color=c, alpha=0.2, lw=0, step="mid")
                    ax.plot(t[k], P[k], ".", ms=3, color=c, label=f"{rs[-1].get('version', 'V4.3')} P ± σ ({m})")
                    axd.plot(t[k], P[k] - D[k], ".", ms=3, color=c)
            ax.plot(t, G, ".", ms=2, color="0.55", label="Genesis replay P_fit (live, current constants)")
            if ref:
                ax.plot(t, R, ".", ms=2, color="k", label="UNH recorded P_fit (main_results.csv)")
            lo, hi = np.nanpercentile(np.r_[P, G, R], [0.5, 99.5])
            ax.set_ylim(lo - 3, hi + 3)
            dd = np.abs(P - D); dd = dd[np.isfinite(dd)]
            lim = max(3.0, float(np.max(dd)) + 1.0) if dd.size else 3.0
            axd.set_ylim(-lim, lim)
            r = rs[-1]
            ax.set_title(f"sweep {len(rs)}  {r['ts']}  {r['readout_mode']}:  {r.get('estimator', 'V4.3')} P = {r.get('P_pct', r.get('P_V43_pct')):.2f} ± "
                         f"{r['sigma_total_pp']:.2f} pp  ({r.get('P_source')})   Genesis P_fit = "
                         f"{r.get('genesis_P_fit')}   UNH recorded P_fit = {ref.get(r['ts'], 'n/a')}\nabs. scale: {r.get('abs_scale_status')}", fontsize=9)
            ax.legend(loc="lower right", fontsize=8)
        else:
            ax.set_title(state["status"])
        ax.set_ylabel("P (%)")
        axd.axhline(0, color="k", lw=0.6)
        axd.set_ylabel("V4.4 − P_fit (pp)")
        if rs:
            axd.set_title(f"V4.4 − {dlab}", fontsize=8, loc="left")
        axd.set_xlabel("minutes since first sweep")
        ax.grid(alpha=0.3); axd.grid(alpha=0.3)
        if a.save:
            fig.savefig(a.save, dpi=110)

    anim = FuncAnimation(fig, draw, interval=700, cache_frame_data=False)
    if a.save and a.exit_after:
        end = time.time() + a.exit_after
        while time.time() < end:
            time.sleep(1); draw()
        return
    if a.exit_after:
        fig.canvas.new_timer(interval=int(a.exit_after * 1000), callbacks=[(plt.close, [fig], {})]).start()
    plt.show()
    del anim


if __name__ == "__main__":
    main()
