"""Live plot of predicted polarization: UNH AI (stream 8791), optionally V4.4 (stream 8790) and Genesis P_fit.

    python -m unh_pol_estimator.live_plot                    # UNH AI overlaid with V4.4 (if running) and P_fit
    python -m unh_pol_estimator.live_plot --ai-only          # UNH AI and P_fit only
    python -m unh_pol_estimator.live_plot --save live.png    # also write a PNG at each refresh

Read-only: it only subscribes to the loopback result streams of the listeners. V4.4 is shown when its
listener (genesis_integrate, `python -m v43_online.listener`) is running; otherwise only UNH AI and P_fit.
"""
import argparse, json, socket, threading, time
from datetime import datetime

import matplotlib
import numpy as np


def _t(ts):
    for fmt in ("%m/%d/%Y %I:%M:%S %p", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(str(ts), fmt).timestamp()
        except ValueError:
            pass
    return time.time()


def reader(name, host, port, store, lock, state):
    while True:
        try:
            s = socket.create_connection((host, port), timeout=2)
        except OSError:
            state[name] = f"waiting for {name} on :{port}"
            time.sleep(1)
            continue
        s.settimeout(None)
        state[name] = "connected"
        for line in s.makefile("r"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("ok") and r.get("P_pct") is not None:
                with lock:
                    store[name][r.get("ts")] = r
        state[name] = f"{name} stream closed"
        time.sleep(1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--ai-port", type=int, default=8791, help="UNH AI listener result stream")
    ap.add_argument("--v44-port", type=int, default=8790, help="V4.4 listener result stream (0 = do not show)")
    ap.add_argument("--ai-only", action="store_true", help="do not overlay V4.4")
    ap.add_argument("--save", default=None, help="write a PNG at each refresh")
    ap.add_argument("--exit-after", type=float, default=0, help="stop after N s (headless tests)")
    a = ap.parse_args(argv)
    if a.save and a.exit_after:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation
    if not a.save and matplotlib.get_backend().lower() in ("agg", "pdf", "svg", "ps", "template"):
        a.save, a.exit_after = "live_plot.png", a.exit_after or 24 * 3600
        print(f"[live_plot] no GUI backend; writing {a.save} at each refresh", flush=True)

    store, lock, state = {"UNH AI": {}, "V4.4": {}}, threading.Lock(), {}
    threading.Thread(target=reader, args=("UNH AI", a.host, a.ai_port, store, lock, state), daemon=True).start()
    if a.v44_port and not a.ai_only:
        threading.Thread(target=reader, args=("V4.4", a.host, a.v44_port, store, lock, state), daemon=True).start()

    fig, (ax, axd) = plt.subplots(2, 1, figsize=(11, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1.3]})
    try:
        fig.canvas.manager.set_window_title("Predicted polarization, live (read-only)")
    except AttributeError:
        pass
    t0 = [None]

    def draw(_=None):
        with lock:
            ai, v4 = dict(store["UNH AI"]), dict(store["V4.4"])
        ax.clear(); axd.clear()
        if ai or v4:
            keys = sorted(set(ai) | set(v4), key=_t)
            t = np.array([_t(k) for k in keys])
            t0[0] = t0[0] or t[0]
            t = (t - t0[0]) / 60.0
            get = lambda d, f: np.array([np.nan if d.get(k, {}).get(f) is None else d[k][f] for k in keys], float)
            Pa, Sa, Pv = get(ai, "P_pct"), get(ai, "sigma_all_pp"), get(v4, "P_pct")
            G = np.where(np.isnan(get(ai, "genesis_P_fit")), get(v4, "genesis_P_fit"), get(ai, "genesis_P_fit"))
            if ai:
                ax.fill_between(t, Pa - Sa, Pa + Sa, color="tab:blue", alpha=0.2, lw=0)
                ax.plot(t, Pa, ".", ms=3, color="tab:blue", label="UNH AI P ± σ (all classes)")
            if v4:
                ax.plot(t, Pv, ".", ms=3, color="tab:red", label="V4.4 P")
            ax.plot(t, G, ".", ms=2, color="0.5", label="Genesis P_fit")
            ref, rlab = (Pv, "V4.4") if v4 else (G, "P_fit")
            if ai:
                axd.plot(t, Pa - ref, ".", ms=3, color="tab:blue", label=f"UNH AI − {rlab}")
            if v4:
                axd.plot(t, G - Pv, ".", ms=2, color="0.5", label="P_fit − V4.4")
            vals = np.r_[Pa, Pv, G]
            if np.isfinite(vals).any():
                lo, hi = np.nanpercentile(vals, [0.5, 99.5]); ax.set_ylim(lo - 3, hi + 3)
            dif = np.r_[Pa - ref, G - Pv] if v4 else Pa - ref
            m = np.nanpercentile(np.abs(dif), 99) if np.isfinite(dif).any() else 1.0
            axd.set_ylim(-max(1.0, 1.2 * m), max(1.0, 1.2 * m)); axd.legend(loc="lower left", fontsize=8)
            k = keys[-1]; r = ai.get(k) or v4.get(k)
            txt = f"sweep {len(keys)}  {k}  {r.get('readout_mode')}"
            if k in ai:
                txt += f"   UNH AI {ai[k]['P_pct']:.2f} ± {ai[k]['sigma_all_pp']:.2f}"
            if k in v4:
                txt += f"   V4.4 {v4[k]['P_pct']:.2f}"
            if r.get("genesis_P_fit") is not None:
                txt += f"   P_fit {r['genesis_P_fit']:.2f}"
            ax.set_title(txt + " %", fontsize=9)
            ax.legend(loc="lower right", fontsize=8)
        else:
            ax.set_title("; ".join(state.values()) or "starting")
        ax.set_ylabel("P (%)"); axd.set_ylabel("difference (pp)"); axd.axhline(0, color="k", lw=0.6)
        axd.set_xlabel("minutes since first sweep"); ax.grid(alpha=0.3); axd.grid(alpha=0.3)
        if a.save:
            fig.savefig(a.save, dpi=110)

    if a.save and a.exit_after:
        end = time.time() + a.exit_after
        while time.time() < end:
            time.sleep(1); draw()
        return
    anim = FuncAnimation(fig, draw, interval=700, cache_frame_data=False)
    if a.exit_after:
        fig.canvas.new_timer(interval=int(a.exit_after * 1000), callbacks=[(plt.close, [fig], {})]).start()
    plt.show()
    del anim


if __name__ == "__main__":
    main()
