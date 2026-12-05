import json, os
import pytest
import numpy as np
from v43_online.calibrate import read_record, sweep_noise
from v43_online.estimator import V43Online

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "config", "unh_2025-12_dbutanol.json")
REC = os.path.join(ROOT, "demo", "data", "data_record_2025-12-15-16.csv")
TAGS = os.path.join(ROOT, "demo", "data", "main_results.csv")


def test_pynmr_event_file(tmp_path):
    f = np.linspace(31.43, 32.23, 512)
    rng = np.random.default_rng(0)
    p = tmp_path / "events.txt"
    with open(p, "w") as fh:
        for k in range(3):
            fh.write(json.dumps(dict(freq_list=f.tolist(), phase=(0.5 + 1e-3 * rng.standard_normal(512)).tolist(),
                                     stop_time=f"2026-12-01 10:0{k}:00+00:00", stop_stamp=1e9 + 60 * k)) + "\n")
    tags = tmp_path / "tags.csv"
    tags.write_text("timestamp,mode,tag\n2026-12-01 10:00:00+00:00,Phase,baseline\n2026-12-01 10:02:00+00:00,Phase,equilibrium\n")
    f2, X, M = read_record(str(p), tags=str(tags))
    assert X.shape == (2, 512) and np.allclose(f2, f)
    assert list(M["tag"]) == ["baseline", "equilibrium"] and M["t_s"].iloc[1] == 120


@pytest.mark.skipif(not os.path.exists(REC), reason="recorded UNH data not included")
def test_data_record_with_tags():
    f, X, M = read_record(REC, tags=TAGS)
    assert X.shape[1] == 451 and len(f) == 451 and len(M) == len(X)
    ph = X[(M["mode"] == "Phase").values & (M["tag"] == "baseline").values]
    assert len(ph) > 50 and 2e-5 < np.median(sweep_noise(ph)) < 2e-4


def test_mode_without_calibration_is_flagged(tmp_path):
    cfg = json.load(open(CFG)); del cfg["modes"]["Operating"]
    p = tmp_path / "phase_only.json"; p.write_text(json.dumps(cfg))
    e = V43Online(str(p), readout="Operating")
    r = e.process(dict(type="fit", fit_type="equilibrium", raw=(1e-3 * np.ones(451)).tolist(),
                       freqs_mhz=np.linspace(31.5, 31.9, 451).tolist()))
    assert not r["ok"] and "NO_CALIBRATION_FOR_MODE" in r["warnings"]
