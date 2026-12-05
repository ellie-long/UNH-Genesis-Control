"""Run V4.4 (default) or V4.3 beside the UNH Genesis online fitter, read-only.

Subscribes to the Genesis fit-result publish stream (loopback, default 127.0.0.1:8778), refits each
sweep's raw array with the chosen estimator and writes its own outputs. Nothing is sent back to Genesis.

    python -m v43_online.listener                      # V4.4 -> results_v44.csv
    python -m v43_online.listener --estimator v43      # V4.3 -> results_v43.csv
    python -m v43_online.listener --readout Phase --epics-prefix V43:
"""
import argparse, json, os, queue, socket, sys, threading, time
from .estimator import V43Online
from .sinks import CsvSink, NdjsonPublisher, EpicsSink

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config")
DEFAULT_CONFIG = {"v43": os.path.join(CONFIG_DIR, "unh_2025-12_dbutanol.json"),
                  "v44": os.path.join(CONFIG_DIR, "unh_2025-12_dbutanol_v44.json"),
                  "v45": os.path.join(CONFIG_DIR, "unh_2025-12_dbutanol_v45.json")}


TAG = "[v44]"


def reader(host, port, q, stop, retry=2.0):
    """Drain the Genesis stream into a local queue immediately, so the Genesis publisher (0.25 s send
    timeout) never drops us while the estimator is fitting."""
    while not stop.is_set():
        try:
            with socket.create_connection((host, port), timeout=5) as s:
                s.settimeout(None)
                print(f"{TAG} subscribed to {host}:{port}", flush=True)
                for line in s.makefile("rb"):
                    line = line.strip()
                    if line:
                        try:
                            q.put(json.loads(line))
                        except ValueError:
                            print(f"{TAG} bad JSON line skipped", flush=True)
                    if stop.is_set():
                        return
            print(f"{TAG} stream closed; reconnecting", flush=True)
        except OSError as e:
            if not stop.is_set():
                print(f"{TAG} waiting for Genesis publisher at {host}:{port} ({e.__class__.__name__})", flush=True)
        stop.wait(retry)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--estimator", default="v44", choices=["v43", "v44", "v45"])
    ap.add_argument("--config", default=None, help="default: the UNH Dec-2025 config of the chosen estimator")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8778, help="Genesis publish port")
    ap.add_argument("--readout", default="auto", choices=["auto", "Operating", "Phase"],
                    help="Q-meter readout mode; auto detects it per sweep")
    ap.add_argument("--ssrf-policy", default="genesis", choices=["genesis", "always", "never"],
                    help="report free-Q P when Genesis fit_type is ssRF (genesis), always, or never")
    ap.add_argument("--phase-sigma", default="nominal", choices=["nominal", "conservative"])
    ap.add_argument("--csv", default=None, help="default: results_<estimator>.csv")
    ap.add_argument("--publish-port", type=int, default=8790, help="loopback result stream (0 = off)")
    ap.add_argument("--epics-prefix", default=None, help="serve result PVs under this prefix (needs softioc)")
    ap.add_argument("--idle-exit", type=float, default=0, help="exit after N s without sweeps (testing)")
    a = ap.parse_args(argv)

    if a.estimator == "v45":
        from .v45 import V45Online as Est
    elif a.estimator == "v44":
        from .v44 import V44Online as Est
    else:
        Est = V43Online
    global TAG
    TAG = f"[{a.estimator}]"
    cfg_path = a.config or DEFAULT_CONFIG[a.estimator]
    est = Est(cfg_path, readout=a.readout, ssrf_policy=a.ssrf_policy, phase_sigma=a.phase_sigma)
    print(f"{TAG} estimator {est.ESTIMATOR}, config {os.path.basename(cfg_path)}", flush=True)
    a.csv = a.csv or f"results_{a.estimator}.csv"
    sinks = [CsvSink(a.csv)]
    if a.publish_port:
        if a.publish_port == a.port:
            ap.error("--publish-port must differ from the Genesis port")
        sinks.append(NdjsonPublisher(a.publish_port))
    if a.epics_prefix:
        sinks.append(EpicsSink(a.epics_prefix))
    q, stop = queue.Queue(), threading.Event()
    threading.Thread(target=reader, args=(a.host, a.port, q, stop), daemon=True).start()
    n, last = 0, time.time()
    try:
        while True:
            try:
                msg = q.get(timeout=1.0)
            except queue.Empty:
                if a.idle_exit and n and time.time() - last > a.idle_exit:
                    break
                continue
            last = time.time()
            if msg.get("type") != "fit":
                continue
            try:
                res = est.process(msg)
            except Exception as e:          # one bad sweep must not stop the listener
                res = dict(type="nmr_ai_result", estimator=est.ESTIMATOR, ts=msg.get("ts"), ok=False, warnings=[f"ERROR:{e.__class__.__name__}:{e}"])
            for s in sinks:
                s.write(res)
            n += 1
            if n <= 3 or n % 100 == 0:
                print(f"{TAG} {n} {res.get('ts')} {res.get('readout_mode')} P={res.get('P_pct')} "
                      f"sigma={res.get('sigma_total_pp')} backlog={q.qsize()} {res.get('warnings')}", flush=True)
    except KeyboardInterrupt:
        pass
    stop.set()
    print(f"{TAG} done: {n} sweeps", flush=True)


if __name__ == "__main__":
    sys.exit(main())
