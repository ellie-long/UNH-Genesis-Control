"""Send a PyNMR-format JSONL file to a listener exactly as PyNMR does (TCP client, CRLF lines, send-only).
With --genesis-port 8777 every event also goes to the Genesis online fitter, on its own connection that waits for
the fitter's reply line, as PyNMR's `fitter` destination (data_streamer.yaml) does.
Also converts a Genesis/LabVIEW data_record CSV into PyNMR-format events on the UNH grid (--from-record)."""
import argparse, csv, glob, json, os, queue, socket, sys, threading, time


def from_record(path, start, limit):
    here = os.path.dirname(os.path.abspath(__file__))
    g = [os.environ.get("GENESIS_DIR", ""), os.path.join(here, "..", ".."), "/home/ubuntu/work/mac_test/genesis_integrate"]
    sys.path.insert(0, next(d for d in g if d and os.path.isdir(os.path.join(d, "online_fitter"))))
    from online_fitter import replay_source
    n = 0
    for sw in replay_source.iter_sweeps(path, start=start):
        c, s, raw = sw["centfreq_mhz"], sw["span_mhz"], list(sw["raw"]); N = len(raw)
        f = [c + s * (i / N - 0.5) for i in range(N)]
        yield dict(type="sweep", ts=sw["ts"], centfreq_mhz=c, span_mhz=s, npts=N, raw=raw,
                   baseline_sub=list(sw["baseline_sub"]), fitsub=list(sw["baseline_sub"]), source="labview-record",
                   uniform_axis=True, freqs_mhz=f, channel="UNH-record", sweeps=None)
        n += 1
        if limit and n >= limit:
            return


GENESIS_FIELDS = ["ts", "fit_type", "ok", "P_fit", "P_area", "Q_fit", "warning", "error", "t_done_unix"]


def genesis_sender(host, port, q, stats, log_path=None):
    """PyNMR `fitter` destination: one connection, one reply line per sweep. Replies go to log_path (CSV)."""
    sock = rd = None
    fh = w = None
    if log_path:
        new = not os.path.exists(log_path)
        fh = open(log_path, "a", newline="")
        w = csv.DictWriter(fh, fieldnames=GENESIS_FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
    while True:
        m = q.get()
        if m is None:
            break
        try:
            if sock is None:
                sock = socket.create_connection((host, port), timeout=2); sock.settimeout(60); rd = sock.makefile("rb")
            sock.sendall((json.dumps(m) + "\r\n").encode())
            rep = json.loads(rd.readline() or b"{}")
            stats["ok" if rep.get("ok") else "bad"] += 1
            if w is not None:
                w.writerow(dict(rep, ts=m.get("ts"), t_done_unix=time.time())); fh.flush()
        except (OSError, ValueError) as e:
            stats["down"] += 1
            if stats["down"] == 1:
                print(f"[replay] Genesis online fitter at {host}:{port} unavailable ({e}); start it first", flush=True)
            if sock is not None:
                sock.close()
            sock = None
    stats["t_end"] = time.time()
    if fh is not None:
        fh.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path"); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--port", type=int, default=8780, help="listener port (0 = only convert, with --save-jsonl)")
    ap.add_argument("--rate", type=float, default=0, help="events/s (0 = as fast as possible)")
    ap.add_argument("--from-record", action="store_true"); ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--genesis-port", type=int, default=0, help="also send every event to the Genesis online fitter (8777)")
    ap.add_argument("--run", default=None, help="run folder for genesis_reply.csv (default: newest runs/pynmr_* here)")
    ap.add_argument("--save-jsonl", default=None, help="with --from-record: also write the converted events")
    a = ap.parse_args(argv)
    if a.from_record:
        msgs = list(from_record(a.path, a.start, a.limit))
    else:
        msgs = [json.loads(l) for l in open(a.path) if l.strip()]
    if a.save_jsonl:
        with open(a.save_jsonl, "w") as fh:
            for m in msgs:
                fh.write(json.dumps(m) + "\r\n")
        print(f"[replay] wrote {len(msgs)} events to {a.save_jsonl}", flush=True)
    if a.port == 0:
        return 0
    gq, stats, gt = queue.Queue(), dict(ok=0, bad=0, down=0), None
    if a.genesis_port:
        runs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", "pynmr_*")))
        run = a.run or (runs[-1] if runs else None)
        log = os.path.join(run, "genesis_reply.csv") if run else None
        if log:
            print(f"[replay] Genesis replies -> {log}", flush=True)
        gt = threading.Thread(target=genesis_sender, args=(a.host, a.genesis_port, gq, stats, log)); gt.start()
    t0, n = time.time(), 0
    with socket.create_connection((a.host, a.port), timeout=5) as s:
        for _ in range(a.repeat):
            for m in msgs:
                s.sendall((json.dumps(m) + "\r\n").encode()); n += 1
                gq.put(m)
                if a.rate:
                    time.sleep(1.0 / a.rate)
    print(f"[replay] sent {n} events to the AI/V4.5.1 listener on {a.port} in {time.time() - t0:.1f} s", flush=True)
    if gt is not None:
        print(f"[replay] waiting for the Genesis online fitter to answer all {n} ...", flush=True)
        gq.put(None); gt.join()
        print(f"[replay] Genesis online fitter answered {stats['ok']} ok, {stats['bad']} with an error, "
              f"{stats['down']} not delivered, {stats['t_end'] - t0:.1f} s after the first event", flush=True)


if __name__ == "__main__":
    sys.exit(main())
