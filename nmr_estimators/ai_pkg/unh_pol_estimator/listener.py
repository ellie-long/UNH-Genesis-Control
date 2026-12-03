"""Run the AI estimator beside the UNH Genesis online fitter, read-only.

Subscribes to the Genesis fit publish stream (default 127.0.0.1:8778), estimates P for each sweep and writes its
own CSV and an optional loopback NDJSON result stream (default port 8791). Nothing is sent back to Genesis.

    python -m unh_pol_estimator.listener --csv results_ai.csv
"""
import argparse, csv, json, math, queue, socket, sys, threading, time

from .online import AIOnline

FIELDS = ["ts", "ok", "estimator", "readout_mode", "genesis_fit_type", "P_pct", "sigma_all_pp", "sigma_noise_pp", "sigma_setup_pp",
          "sigma_eta_pp", "sigma_gain_pp", "sigma_covariate_pp", "sigma_qviol_pp", "alignment_bias_pp", "P_qtied_pct",
          "model_used", "P_equilibrium_pct", "P_holeburnt_pct", "sigma_holeburn_pp",
          "in_domain", "flag_Q_violation", "flag_out_of_range", "flag_hole_burnt", "gain_removed", "genesis_P_fit", "genesis_Q_fit", "warnings"]


def _clean(v):
    return None if isinstance(v, float) and not math.isfinite(v) else v


class CsvSink:
    def __init__(self, path):
        self.fh = open(path, "a", newline="")
        self.w = csv.DictWriter(self.fh, fieldnames=FIELDS, extrasaction="ignore")
        if self.fh.tell() == 0:
            self.w.writeheader()

    def write(self, res):
        row = dict(res); row["warnings"] = ";".join(res.get("warnings", []))
        self.w.writerow(row); self.fh.flush()


class NdjsonPublisher:
    """Loopback-only fan-out of results, one JSON object per line; slow subscribers are dropped."""
    def __init__(self, port, host="127.0.0.1"):
        self.subs, self.lock = set(), threading.Lock()
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((host, port)); self.srv.listen(8)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            c.settimeout(0.25)
            with self.lock:
                self.subs.add(c)

    def write(self, res):
        line = (json.dumps({k: _clean(v) for k, v in res.items()}) + "\n").encode()
        with self.lock:
            subs = list(self.subs)
        for c in subs:
            try:
                c.sendall(line)
            except OSError:
                with self.lock:
                    self.subs.discard(c)
                c.close()


def reader(host, port, q, stop, retry=2.0):
    while not stop.is_set():
        try:
            with socket.create_connection((host, port), timeout=5) as s:
                s.settimeout(None)
                print(f"[ai] subscribed to {host}:{port}", flush=True)
                for line in s.makefile("rb"):
                    line = line.strip()
                    if line:
                        try:
                            q.put(json.loads(line))
                        except ValueError:
                            pass
                    if stop.is_set():
                        return
        except OSError as e:
            if not stop.is_set():
                print(f"[ai] waiting for Genesis at {host}:{port} ({e.__class__.__name__})", flush=True)
        stop.wait(retry)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8778, help="Genesis publish port")
    ap.add_argument("--readout", default="auto", choices=["auto", "Operating", "Phase"])
    ap.add_argument("--csv", default="results_ai.csv")
    ap.add_argument("--publish-port", type=int, default=8791, help="loopback result stream (0 = off)")
    ap.add_argument("--idle-exit", type=float, default=0, help="exit after N s without sweeps (testing)")
    a = ap.parse_args(argv)
    est = AIOnline(readout=a.readout)
    sinks = [CsvSink(a.csv)] + ([NdjsonPublisher(a.publish_port)] if a.publish_port else [])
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
            except Exception as e:
                res = dict(type="nmr_ai_result", estimator=est.ESTIMATOR, ts=msg.get("ts"), ok=False, warnings=[f"ERROR:{e.__class__.__name__}:{e}"])
            for s in sinks:
                s.write(res)
            n += 1
            if n <= 3 or n % 100 == 0:
                print(f"[ai] {n} {res.get('ts')} {res.get('readout_mode')} P={res.get('P_pct')} sigma={res.get('sigma_all_pp')} {res.get('warnings')}", flush=True)
    except KeyboardInterrupt:
        pass
    stop.set()
    print(f"[ai] done: {n} sweeps", flush=True)


if __name__ == "__main__":
    sys.exit(main())
