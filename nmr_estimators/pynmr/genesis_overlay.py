"""Start the Genesis online fitter GUI with AI v1.9.0 and V4.5.1 overlaid in its Polarizations panel.
Genesis itself is not modified: this wraps its GUI class at start-up and subscribes (read-only) to the
AI (8793) and V4.5.1 (8792) result streams of start_pynmr.sh. Each AI / V4.5.1 point is drawn at the
same time position as Genesis's point for the same sweep (matched by the sweep timestamp).
    python3 nmr_estimators/pynmr/genesis_overlay.py --mode equilibrium   (from the Genesis repository root)     (any online_fitter.run options)"""
import json, os, socket, sys, threading, time

OVERLAY = [("AI v1.9.0", 8793, "#39ff6a"), ("V4.5.1", 8792, "#ffe14d")]


def _find_genesis():
    for d in (os.environ.get("GENESIS_DIR"), os.getcwd(), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."),
              os.path.expanduser("~/Downloads/UNH-Genesis-Control")):
        if d and os.path.isfile(os.path.join(d, "online_fitter", "run.py")):
            return d
    sys.exit("[overlay] UNH-Genesis-Control not found: run this from inside that folder (or set GENESIS_DIR)")


def _reader(name, port, store, lock):
    while True:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
                s.settimeout(None)
                for line in s.makefile("rb"):
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    ts, p = r.get("ts"), r.get("P_pct")
                    if ts is None:
                        continue
                    ok = isinstance(p, (int, float)) and p == p and r.get("ok", True) is not False
                    with lock:
                        store[name][ts] = float(p) if ok else None
        except OSError:
            pass
        time.sleep(1)


def install(gui):
    import numpy as np
    import pyqtgraph as pg
    from pyqtgraph.Qt import QtCore, QtWidgets
    W = gui.NMRWindow
    orig_init, orig_append, orig_clear = W.__init__, W._append_history, W._clear_strip

    def __init__(self, *a, **k):
        orig_init(self, *a, **k)
        self._ov_lock, self._ov_x = threading.Lock(), {}
        self._ov = {name: {} for name, _, _ in OVERLAY}
        self._ov_curves = {}
        for name, port, color in OVERLAY:
            self._ov_curves[name] = self.p_strip.plot(pen=None, symbol="o", symbolSize=4, symbolBrush=pg.mkColor(color),
                                                      symbolPen=None, name=f"P {name}")
            threading.Thread(target=_reader, args=(name, port, self._ov, self._ov_lock), daemon=True).start()
        self._ov_vals = {}
        try:
            lay = self._side_panel.layout()
            at = next(i for i in range(lay.count()) if lay.itemAt(i).layout() is not None
                      and lay.itemAt(i).layout().indexOf(self.pq_labels["P_fit"]) >= 0)
            grid = QtWidgets.QGridLayout(); grid.setHorizontalSpacing(8); grid.setVerticalSpacing(1)
            for i, (name, _, color) in enumerate(OVERLAY):
                nm = QtWidgets.QLabel(f"P ({name})"); nm.setStyleSheet("color:#9aa4ae; font-size:10pt;")
                val = QtWidgets.QLabel("--"); val.setStyleSheet(f"color:{color}; font-size:22pt; font-weight:bold;")
                val.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                val.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
                lag = QtWidgets.QLabel(""); lag.setStyleSheet("color:#9aa4ae; font-size:9pt;"); lag.setWordWrap(True)
                lag.setAlignment(QtCore.Qt.AlignRight)
                grid.addWidget(nm, 2 * i, 0); grid.addWidget(val, 2 * i, 1); grid.addWidget(lag, 2 * i + 1, 0, 1, 2)
                self._ov_vals[name] = (val, lag)
            grid.setColumnStretch(1, 1)
            lay.insertLayout(at + 1, grid)
        except Exception as e:
            self._append_warning(f"overlay: could not add the live AI / V4.5.1 readouts ({e})")
        self._ov_timer = QtCore.QTimer(self)
        self._ov_timer.timeout.connect(self._ov_redraw)
        self._ov_timer.start(500)
        self._append_warning("overlay: AI v1.9.0 (8793, green) and V4.5.1 (8792, yellow) in Polarizations")

    def _append_history(self, item):
        orig_append(self, item)
        if item.get("ts") is not None and len(self._t):
            self._ov_x[item["ts"]] = self._t[-1]

    def _clear_strip(self):
        orig_clear(self)
        self._ov_x = {}
        with self._ov_lock:
            for d in self._ov.values():
                d.clear()

    def _ov_redraw(self):
        try:
            with self._ov_lock:
                snap = {k: dict(v) for k, v in self._ov.items()}
            counts = []
            for name, _, _ in OVERLAY:
                pts = [(self._ov_x[ts], p) for ts, p in snap[name].items() if p is not None and ts in self._ov_x]
                if pts:
                    pts.sort()
                    self._ov_curves[name].setData(np.array([x for x, _ in pts]), np.array([y for _, y in pts]))
                counts.append(f"{name}: {len(snap[name])}")
                if name in self._ov_vals and snap[name]:
                    ts, p = next(reversed(snap[name].items()))
                    val, lag = self._ov_vals[name]
                    val.setText("--" if p is None else f"{p:.2f} %")
                    behind = max(0, len(self._ov_x) - len(snap[name]))
                    when = " ".join(str(ts).split()[1:]) or str(ts)
                    lag.setText(f"sweep {when}" + (f",  {behind} behind" if behind else ""))
            self.p_strip.setTitle(f"Polarizations   |   Genesis P (fit): {len(self._ov_x)}   " + "   ".join(counts))
        except Exception:
            pass

    W.__init__, W._append_history, W._clear_strip, W._ov_redraw = __init__, _append_history, _clear_strip, _ov_redraw


def main():
    d = _find_genesis()
    sys.path.insert(0, d)
    os.chdir(d)
    from online_fitter import gui, run
    install(gui)
    print("[overlay] Genesis GUI with AI v1.9.0 (green) and V4.5.1 (yellow) overlaid in Polarizations", flush=True)
    return run.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
