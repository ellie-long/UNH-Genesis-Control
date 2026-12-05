"""One live window for the PyNMR stream: AI v1.9.0 (8793), V4.5.1 (8792) and the Genesis online fit (8778, P_fit).
Top: P vs sweep time. Bottom: AI - V4.5.1 and Genesis - V4.5.1. Title: how many sweeps each one has finished.
Reads the run folder's CSVs (ai19.csv, v45.csv, genesis.csv / genesis_reply.csv), so it shows results finished before the window opened;
without a run folder it listens on the publish ports instead.
    python3 live_compare.py [--run runs/pynmr_<stamp>] [--save out.png --exit-after 60]"""
import argparse, csv, glob, io, json, os, socket, threading, time
from datetime import datetime

import matplotlib
import numpy as np

SRC = {"AI v1.9.0": (8793, "P_pct", "tab:blue"), "V4.5.1": (8792, "P_pct", "tab:orange"),
       "Genesis online fit": (8778, "P_fit", "tab:green")}


def t_of(ts):
    for fmt in ("%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(str(ts).strip(), fmt).timestamp()
        except ValueError:
            pass
    return None


CSV = {"AI v1.9.0": "ai19.csv", "V4.5.1": "v45.csv", "Genesis online fit": "genesis.csv"}


def add(name, ts, p, ok, data, lock):
    t = t_of(ts)
    if t is None:
        return
    try:
        p = float(p)
    except (TypeError, ValueError):
        p = None
    with lock:
        data[name]["seen"].add(ts)
        if p is not None and np.isfinite(p) and str(ok) not in ("False", "false"):
            data[name]["P"][ts] = (t, p)


def tailer(name, path, key, data, lock):
    pos, header = 0, None
    while True:
        try:
            with open(path, newline="") as fh:
                fh.seek(pos)
                chunk = fh.read()
            done = chunk[:chunk.rfind("\n") + 1]
            pos += len(done.encode())
            for row in csv.reader(io.StringIO(done)):
                if not row:
                    continue
                if header is None:
                    header = row; continue
                r = dict(zip(header, row))
                add(name, r.get("ts"), r.get(key), r.get("ok", True), data, lock)
        except OSError:
            pass
        time.sleep(1)


def reader(name, port, key, data, lock):
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.settimeout(None)
                for line in s.makefile("rb"):
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if name.startswith("Genesis") and r.get("type") != "fit":
                        continue
                    add(name, r.get("ts"), r.get(key), r.get("ok", True), data, lock)
        except OSError:
            pass
        time.sleep(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", default=None, help="run folder (default: newest runs/pynmr_* next to this script)")
    ap.add_argument("--save", default=None); ap.add_argument("--exit-after", type=float, default=0)
    a = ap.parse_args()
    if a.save:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation
    data, lock, t_start = {k: {"seen": set(), "P": {}} for k in SRC}, threading.Lock(), time.time()
    runs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "pynmr_*")))
    def n_rows(d):
        return sum(max(0, sum(1 for _ in open(f)) - 1) for f in glob.glob(os.path.join(d, "*.csv")))
    with_data = [d for d in runs if n_rows(d) > 0]
    run = a.run or (with_data[-1] if with_data else (runs[-1] if runs else None))
    for k, (port, key, _) in SRC.items():
        if run:
            threading.Thread(target=tailer, args=(k, os.path.join(run, CSV[k]), key, data, lock), daemon=True).start()
            if k.startswith("Genesis"):
                threading.Thread(target=tailer, args=(k, os.path.join(run, "genesis_reply.csv"), key, data, lock),
                                 daemon=True).start()
        else:
            threading.Thread(target=reader, args=(k, port, key, data, lock), daemon=True).start()
    print(f"[live] reading {run}" if run else "[live] no run folder: listening on 8793 / 8792 / 8778", flush=True)
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(12, 7), sharex=True, gridspec_kw=dict(height_ratios=[2, 1]))
    fig.canvas.manager.set_window_title("PyNMR stream: AI v1.9.0 vs V4.5.1 vs Genesis") if not a.save else None

    def draw(_=None):
        with lock:
            snap = {k: (len(v["seen"]), dict(v["P"])) for k, v in data.items()}
        allt = [t for _, P in snap.values() for t, _ in P.values()]
        if not allt:
            ax.set_title("waiting for results ...", fontsize=10); return
        t0 = min(allt)
        ax.cla(); bx.cla()
        V = snap["V4.5.1"][1]
        for k, (n, P) in snap.items():
            if P:
                x = np.array([(t - t0) / 60 for t, _ in P.values()]); y = np.array([p for _, p in P.values()])
                ax.scatter(x, y, s=4, color=SRC[k][2], label=f"{k} ({n} done)")
            if k != "V4.5.1":
                common = [ts for ts in P if ts in V]
                if common:
                    d = np.array([P[ts][1] - V[ts][1] for ts in common])
                    bx.scatter([(P[ts][0] - t0) / 60 for ts in common], d, s=4, color=SRC[k][2],
                               label=f"{k} - V4.5.1: {np.median(d):+.2f} pp (median)")
        ax.set_ylabel("P (%)"); ax.grid(alpha=0.3); ax.legend(loc="lower left", fontsize=8, markerscale=3)
        ns = "   ".join(f"{k}: {n}" for k, (n, _) in snap.items())
        ax.set_title(f"sweeps finished after {time.time() - t_start:.0f} s  |  {ns}", fontsize=10)
        bx.axhline(0, color="k", lw=0.8); bx.set_ylabel("difference (pp)"); bx.grid(alpha=0.3)
        bx.set_xlabel("minutes since first sweep (sweep timestamps)")
        if bx.collections:
            bx.legend(loc="upper left", fontsize=8, markerscale=3)
        if a.save:
            fig.savefig(a.save, dpi=110)

    if a.save:
        end = time.time() + (a.exit_after or 60)
        while time.time() < end:
            time.sleep(2); draw()
        return
    _anim = FuncAnimation(fig, draw, interval=1000, cache_frame_data=False)
    if a.exit_after:
        threading.Timer(a.exit_after, lambda: plt.close("all")).start()
    plt.show()


if __name__ == "__main__":
    main()
