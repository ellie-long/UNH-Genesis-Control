"""Outputs for V4.3 results: CSV log, loopback NDJSON publisher, optional EPICS soft-IOC PVs (own prefix)."""
import csv, json, math, socket, threading

CSV_FIELDS = ["ts", "ok", "estimator", "readout_mode", "genesis_fit_type", "P_pct", "P_V43_pct", "sigma_total_pp", "P_source",
              "sigma_noise_pp", "sigma_scatter_pp", "sigma_model_pp", "sigma_lowP_ambig_pp",
              "P_fixedQ_pct", "P_freeQ_pct", "Q_freeQ_pct", "Q_ratio_freeQ", "qrms_fixedQ", "qrms_freeQ",
              "shift_mhz", "sig_phase_rad", "gain", "genesis_P_fit", "genesis_Q_fit", "genesis_P_area",
              "t_fit_s", "warnings", "abs_scale_status", "config_id",
              "version", "P_V44_pct", "P_V45_pct", "Q_ratio_V45", "cal_dlog10C", "cal_dcable_frac", "cal_dphase_slope", "cal_chi2", "sigma_qviol_pp", "P_circfree_pct", "dP_circ_pp", "qrms_circfree",
              "nuis_dlog10C", "nuis_dcable_frac", "nuis_dphase_slope"]


def _clean(v):
    return None if isinstance(v, float) and not math.isfinite(v) else v


class CsvSink:
    def __init__(self, path):
        self.fh = open(path, "a", newline="")
        self.w = csv.DictWriter(self.fh, fieldnames=CSV_FIELDS, extrasaction="ignore")
        if self.fh.tell() == 0:
            self.w.writeheader()

    def write(self, res):
        row = dict(res); row["warnings"] = ";".join(res.get("warnings", []))
        self.w.writerow(row); self.fh.flush()


class NdjsonPublisher:
    """Loopback-only fan-out of V4.3 results (one JSON object per line). Slow subscribers are dropped."""
    def __init__(self, port, host="127.0.0.1"):
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("V4.3 publisher is loopback-only")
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


class EpicsSink:
    """Soft-IOC PVs under a separate prefix (e.g. V43:). Never writes Genesis PVs. Needs `softioc`."""
    FLOAT_PVS = {"P": "P_pct", "SIGMA": "sigma_total_pp", "SIGMA_NOISE": "sigma_noise_pp",
                 "SIGMA_SCATTER": "sigma_scatter_pp", "SIGMA_MODEL": "sigma_model_pp",
                 "SIGMA_LOWP": "sigma_lowP_ambig_pp", "P_FIXEDQ": "P_fixedQ_pct", "P_FREEQ": "P_freeQ_pct",
                 "Q_FREEQ": "Q_freeQ_pct", "Q_RATIO": "Q_ratio_freeQ", "QRMS": "qrms_fixedQ", "GAIN": "gain",
                 "P_GENESIS_FIT": "genesis_P_fit"}
    STR_PVS = {"ESTIMATOR": "estimator", "MODE": "readout_mode", "P_SOURCE": "P_source", "LAST_TS": "ts", "WARNING": "warnings",
               "SCALE_STATUS": "abs_scale_status", "CONFIG_ID": "config_id"}

    def __init__(self, prefix):
        from softioc import softioc, builder, asyncio_dispatcher
        builder.SetDeviceName(prefix.rstrip(":"))
        self.f = {k: builder.aIn(k, initial_value=float("nan"), PREC=3) for k in self.FLOAT_PVS}
        self.s = {k: builder.stringIn(k, initial_value="") for k in self.STR_PVS}
        self.ok = builder.boolIn("OK", ZNAM="NO", ONAM="YES")
        builder.LoadDatabase(); softioc.iocInit(asyncio_dispatcher.AsyncioDispatcher())

    def write(self, res):
        for k, field in self.FLOAT_PVS.items():
            v = res.get(field)
            self.f[k].set(float("nan") if v is None else float(v))
        for k, field in self.STR_PVS.items():
            v = res.get(field)
            v = ";".join(v) if isinstance(v, list) else ("" if v is None else str(v))
            self.s[k].set(v[:39])
        self.ok.set(bool(res.get("ok")))
