"""PyNMR `neural_net` listener: runs AI v1.9.0 and V4.5.1 side by side on PyNMR's event stream (read-only, send-only link).

PyNMR connects to this server (default 127.0.0.1:8780) and sends one JSON object per CRLF line (type "sweep").
The socket thread only parses and queues; each estimator has its own worker and bounded queue (oldest event dropped
when full), so a slow fit never stalls PyNMR. Results go to one CSV per estimator and a loopback NDJSON stream.

    python pynmr_nn_listener.py                      # listen on 8780, AI -> 8793, V4.5.1 -> 8792
    python pynmr_nn_listener.py --only ai --out runs/x
"""
import argparse, csv, json, os, queue, socketserver, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))


def _first(env, *cands):
    if os.environ.get(env):
        return os.environ[env]
    return next((c for c in cands if os.path.isdir(c)), cands[-1])


AI_DIR = _first("AI19_DIR", os.path.join(HERE, "ai_v1.9.0"), os.path.join(HERE, "..", "dev_v19", "ai_v1.9.0"), "/home/ubuntu/work/frozen/ai_v1.9.0")
V45_DIR = _first("V45_DIR", os.path.join(HERE, "v4.5.1"), os.path.join(HERE, "v4.5.0"), "/home/ubuntu/work/frozen/v4.5.0")
UPE_DIR = os.environ.get("UPE_DIR", "/home/ubuntu/work/unh_pol_estimator")   # only if unh_pol_estimator is not pip-installed
for d in (UPE_DIR, V45_DIR, AI_DIR):
    if os.path.isdir(d) and d not in sys.path:
        sys.path.insert(0, d)
os.environ.setdefault("AI18_DIR", AI_DIR)

PYNMR_FIELDS = ["channel", "sweeps", "stop_stamp", "pynmr_pol", "pynmr_area", "pynmr_cc", "npts",
                "centfreq_mhz", "span_mhz", "amplitude_scale", "line_sign"]
OUT_FIELDS = ["ts", "estimator", "ok", "readout_mode", "P_pct", "P_source", "sigma_total_pp", "sigma_all_pp",
              "P_v170_pct", "P_ideal_pct", "cal_spread_pp", "Q_ratio_V45", "t_est_ms", "latency_ms", "t_recv_unix",
              "t_done_unix", "backlog", "dropped",
              "warnings"] + ["pynmr_" + k if not k.startswith("pynmr") else k for k in PYNMR_FIELDS]


def to_estimator_msg(m):
    """PyNMR sweep event -> the message the frozen estimators already read (they use `raw` + `freqs_mhz`)."""
    return dict(type="fit", ts=m.get("ts"), raw=m.get("raw") or [], freqs_mhz=m.get("freqs_mhz"),
                baseline_sub=m.get("baseline_sub") or m.get("fitsub") or [], fit_type=None)


class Publisher:
    def __init__(self, port):
        from v43_online.sinks import NdjsonPublisher
        self.p = NdjsonPublisher(port) if port else None

    def write(self, r):
        if self.p:
            self.p.write(r)


class Worker(threading.Thread):
    def __init__(self, name, est, csv_path, port, qmax):
        super().__init__(daemon=True, name=name)
        self.est, self.q, self.dropped, self.n = est, queue.Queue(qmax), 0, 0
        self.fh = open(csv_path, "a", newline="")
        self.w = csv.DictWriter(self.fh, fieldnames=OUT_FIELDS, extrasaction="ignore")
        if self.fh.tell() == 0:
            self.w.writeheader()
        self.pub = Publisher(port)

    def put(self, m):
        while True:
            try:
                self.q.put_nowait((time.time(), m)); return
            except queue.Full:
                try:
                    self.q.get_nowait(); self.dropped += 1
                except queue.Empty:
                    pass

    def run(self):
        while True:
            item = self.q.get()
            if item is None:
                return
            t_recv, m = item
            t0 = time.perf_counter()
            try:
                r = self.est.process(to_estimator_msg(m))
            except Exception as e:  # never let one bad event kill the worker
                r = dict(ok=False, warnings=[f"ERROR:{e.__class__.__name__}:{e}"])
            r = {k: v for k, v in r.items() if not k.startswith("genesis_")}
            t_done = time.time()
            r.update(t_est_ms=1e3 * (time.perf_counter() - t0), t_recv_unix=t_recv, t_done_unix=t_done,
                     latency_ms=1e3 * (t_done - t_recv), backlog=self.q.qsize(), dropped=self.dropped,
                     estimator=getattr(self.est, "ESTIMATOR", self.name), source="pynmr")
            r.setdefault("ts", m.get("ts"))
            for k in PYNMR_FIELDS:
                r[k if k.startswith("pynmr") else "pynmr_" + k] = m.get(k)
            self.n += 1
            self.pub.write(r)
            row = dict(r); row["warnings"] = ";".join(r.get("warnings", []))
            self.w.writerow(row); self.fh.flush()
            if self.n <= 3 or self.n % 50 == 0:
                print(f"[{self.name}] {self.n} {r.get('ts')} {r.get('readout_mode')} P={r.get('P_pct')} "
                      f"{r.get('t_est_ms'):.1f} ms {r.get('warnings')}", flush=True)


def build(only, out, qmax, ai_port, v45_port):
    ws = []
    if only in ("all", "ai"):
        from aical2_online import AI18Online
        ws.append(Worker("ai19", AI18Online(), os.path.join(out, "ai19.csv"), ai_port, qmax))
    if only in ("all", "v45"):
        from v43_online.v45 import V45Online
        cfg = os.path.join(V45_DIR, "config", "unh_2025-12_dbutanol_v45.json")
        ws.append(Worker("v45", V45Online(cfg, readout="auto", ssrf_policy="genesis", phase_sigma="nominal"),
                         os.path.join(out, "v45.csv"), v45_port, qmax))
    return ws


class Relay:
    """Loopback fan-out of the raw PyNMR lines, so other estimator processes (V4.5.1) get every event without
    slowing this one. Each subscriber has its own bounded queue; a subscriber that falls behind loses its oldest lines."""
    def __init__(self, port, qmax=5000):
        import socket
        self.subs, self.lock, self.qmax = [], threading.Lock(), qmax
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", port)); self.srv.listen(4)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            c, _ = self.srv.accept()
            q = queue.Queue(self.qmax)
            with self.lock:
                self.subs.append(q)
            threading.Thread(target=self._send, args=(c, q), daemon=True).start()

    def _send(self, c, q):
        try:
            while True:
                c.sendall(q.get())
        except OSError:
            with self.lock:
                self.subs.remove(q)
            c.close()

    def put(self, line):
        with self.lock:
            subs = list(self.subs)
        for q in subs:
            try:
                q.put_nowait(line)
            except queue.Full:
                try:
                    q.get_nowait(); q.put_nowait(line)
                except (queue.Empty, queue.Full):
                    pass


def handle_line(raw, workers, last):
    try:
        m = json.loads(raw)
    except ValueError:
        print(f"[pynmr] skipped a non-JSON line: {raw[:80]!r}", flush=True); return
    if isinstance(m, dict) and m.get("type") == "sweep":
        last[0] = time.time()
        for w in workers:
            w.put(m)


def follow(port, workers, idle_exit=0.0):
    """Client mode: read the relayed PyNMR stream of another listener process (reconnects until stopped)."""
    import socket
    last, seen = [time.time()], False
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.settimeout(None); print(f"[pynmr] following relay 127.0.0.1:{port}", flush=True); seen = True
                for raw in s.makefile("rb"):
                    handle_line(raw, workers, last)
        except OSError:
            pass
        if idle_exit and seen and time.time() - last[0] > idle_exit and not any(w.q.qsize() for w in workers):
            return
        time.sleep(1)


def serve(host, port, workers, idle_exit=0.0, relay=None):
    last = [time.time()]

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            print(f"[pynmr] connected from {self.client_address[0]}:{self.client_address[1]}", flush=True)
            for raw in self.rfile:
                if relay:
                    relay.put(raw)
                handle_line(raw, workers, last)
            print("[pynmr] disconnected; waiting for reconnect", flush=True)

    class Server(socketserver.ThreadingTCPServer):
        daemon_threads = True
        allow_reuse_address = True

    with Server((host, port), Handler) as srv:
        print(f"[pynmr] listening on {host}:{port} for PyNMR neural_net events", flush=True)
        if idle_exit:
            def watchdog():
                while time.time() - last[0] < idle_exit or any(w.q.qsize() for w in workers):
                    time.sleep(0.5)
                srv.shutdown()
            threading.Thread(target=watchdog, daemon=True).start()
        srv.serve_forever()


GENESIS_FIELDS = ["ts", "fit_type", "mode", "P_fit", "P_area", "Q_fit", "constants_good", "t_done_unix"]


def genesis_tap(port, out):
    """Log the Genesis online fitter's own result (P_fit) for every sweep from its publish stream (read-only)."""
    import socket
    path = os.path.join(out, "genesis.csv")
    new = not os.path.exists(path)
    fh = open(path, "a", newline="")
    w = csv.DictWriter(fh, fieldnames=GENESIS_FIELDS, extrasaction="ignore")
    if new:
        w.writeheader()
    said, n = False, 0
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.settimeout(None)
                print(f"[genesis] subscribed to the Genesis online fitter publish stream 127.0.0.1:{port}", flush=True)
                for raw in s.makefile("rb"):
                    try:
                        m = json.loads(raw)
                    except ValueError:
                        continue
                    if not isinstance(m, dict) or m.get("type") != "fit":
                        continue
                    m["t_done_unix"] = time.time(); n += 1
                    w.writerow(m); fh.flush()
                    if n == 1 or n % 50 == 0:
                        print(f"[genesis] {n} {m.get('ts')} {m.get('fit_type')} P_fit={m.get('P_fit')}", flush=True)
        except OSError:
            if not said:
                print(f"[genesis] waiting for the Genesis online fitter publish stream on 127.0.0.1:{port} ...", flush=True)
                said = True
        time.sleep(1)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8780, help="PyNMR neural_net destination port")
    ap.add_argument("--only", default="all", choices=["all", "ai", "v45"])
    ap.add_argument("--out", default=".", help="directory for ai19.csv / v45.csv")
    ap.add_argument("--queue", type=int, default=20000, help="per-estimator backlog before oldest events are dropped")
    ap.add_argument("--ai-publish-port", type=int, default=8793)
    ap.add_argument("--v45-publish-port", type=int, default=8792)
    ap.add_argument("--relay-port", type=int, default=0, help="also re-serve the raw PyNMR lines on this loopback port")
    ap.add_argument("--follow", type=int, default=0, help="read events from another listener's relay port instead of PyNMR")
    ap.add_argument("--idle-exit", type=float, default=0, help="exit N s after the last event (testing)")
    ap.add_argument("--genesis-tap", type=int, default=0,
                    help="only log the Genesis online fitter's P_fit from its publish port (e.g. 8778) to genesis.csv")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    if a.genesis_tap:
        try:
            genesis_tap(a.genesis_tap, a.out)
        except KeyboardInterrupt:
            pass
        return
    ws = build(a.only, a.out, a.queue, a.ai_publish_port, a.v45_publish_port)
    for w in ws:
        w.start()
    try:
        if a.follow:
            follow(a.follow, ws, a.idle_exit)
        else:
            serve(a.host, a.port, ws, a.idle_exit, Relay(a.relay_port) if a.relay_port else None)
    except KeyboardInterrupt:
        pass
    for w in ws:
        w.q.put(None)
    for w in ws:
        w.join(timeout=30)
        print(f"[{w.name}] processed {w.n}, dropped {w.dropped}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
