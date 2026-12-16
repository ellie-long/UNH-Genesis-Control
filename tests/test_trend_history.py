"""logic_devices/trend_history.py: ring buffer, archive back-fill, published arrays.

The archive files are small synthetic CSVs written exactly the way
logic_devices/archiver.py writes them: {safe_pv_name}_{YYYY-MM-DD}.csv with a
'Timestamp,Value' header and naive local timestamps with milliseconds.
"""

import csv
import importlib
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
import yaml

from cooldown_sim.testing import softioc_stub

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "configs" / "target_physical" / "trend_history" / "settings.yaml"


@pytest.fixture()
def th():
    with softioc_stub.installed() as stub:
        mod = importlib.import_module("logic_devices.trend_history")
        mod._stub = stub
        yield mod


def write_archive(folder: Path, pv: str, rows):
    """rows: (epoch seconds, value) -- written like the archiver, one file per local day."""
    by_day = {}
    for t, v in rows:
        stamp = datetime.fromtimestamp(t)
        by_day.setdefault(stamp.date(), []).append((stamp, v))
    for day, day_rows in by_day.items():
        path = folder / f"{pv.replace(':', '_').replace('/', '_')}_{day:%Y-%m-%d}.csv"
        new = not path.exists()
        with open(path, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["Timestamp", "Value"])
            for stamp, v in day_rows:
                w.writerow([stamp.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], v])


#: a fixed local noon, so a 6 h window never straddles midnight unless a test wants it
NOON = datetime(2026, 6, 17, 12, 0, 0).timestamp()


# ------------------------------------------------------------------ ring buffer
def test_ring_buffer_orders_and_wraps(th):
    rb = th.RingBuffer(2, 4)
    assert rb.count == 0 and math.isnan(rb.last_time())
    for i in range(6):
        rb.append(float(i), [i, 10 * i])
    t, v = rb.ordered()
    assert list(t) == [2, 3, 4, 5] and list(v[1]) == [20, 30, 40, 50]
    assert rb.last_time() == 5.0 and rb.count == 4


def test_ring_buffer_drops_samples_after_a_backward_clock_step(th):
    rb = th.RingBuffer(1, 5)
    for i in range(5):
        rb.append(float(i), [i])
    assert rb.drop_after(2.5) == 2
    t, _ = rb.ordered()
    assert list(t) == [0, 1, 2]
    rb.append(2.7, [9])
    assert list(rb.ordered()[0]) == [0, 1, 2, 2.7]


# ---------------------------------------------------------------- archive files
def test_archive_file_name_matches_the_archiver(th, tmp_path):
    import logic_devices.archiver as archiver  # noqa: F401 - same naming rule
    path = th.archive_file(tmp_path, "UNH:GEN:CRYO:MAG:M1_TI", datetime(2026, 6, 17).date())
    assert path.name == "UNH_GEN_CRYO_MAG_M1_TI_2026-06-17.csv"
    assert th.safe_pv_name("A:B/C") == "A_B_C"


def test_read_archive_spans_days_and_survives_bad_rows(th, tmp_path):
    pv = "UNH:GEN:CRYO:FRIDGE:F1_TI"
    midnight = datetime(2026, 6, 18).timestamp()
    write_archive(tmp_path, pv, [(midnight - 60, 4.2), (midnight - 30, "nan"),
                                 (midnight + 30, 4.3), (midnight + 90, "<ca_nothing disconnected>")])
    with open(tmp_path / "UNH_GEN_CRYO_FRIDGE_F1_TI_2026-06-18.csv", "a", newline="") as fh:
        fh.write("garbage\n2026-06-18 00:00:40.000\nnot a time,1.0\n")
    t, v = th.read_archive(tmp_path, pv, midnight - 3600, midnight + 3600)
    assert list(np.round(t - midnight)) == [-60, -30, 30, 90]
    assert v[0] == pytest.approx(4.2) and math.isnan(v[1]) and v[2] == pytest.approx(4.3)
    assert math.isnan(v[3])                                    # the disconnect is a gap
    # outside the requested span
    t, _ = th.read_archive(tmp_path, pv, midnight, midnight + 60)
    assert list(np.round(t - midnight)) == [30]
    # no file at all
    t, v = th.read_archive(tmp_path, "UNH:NOPE", midnight - 60, midnight)
    assert len(t) == 0 and len(v) == 0


def test_hold_at_carries_values_up_to_max_hold(th):
    rows_t = np.array([0.0, 100.0])
    rows_v = np.array([1.0, 2.0])
    grid = np.array([-10.0, 0.0, 50.0, 99.0, 100.0, 130.0, 200.0])
    out = th.hold_at(rows_t, rows_v, grid, max_hold=60)
    assert math.isnan(out[0])                                  # before the first row
    assert out[1] == 1.0 and out[2] == 1.0
    assert math.isnan(out[3])                                  # 99 s after the last row > 60 s
    assert out[4] == 2.0 and out[5] == 2.0 and math.isnan(out[6])


def test_archive_path_comes_from_the_archiver_settings(th, tmp_path):
    from archive.data_paths import legacy_archive_path
    # the live archiver's own resolution: under the Genesis data root, not the checkout
    live = th.archiver_archive_path(ROOT / "configs/target_physical/archiver/settings.yaml")
    assert live == Path(legacy_archive_path("archive/subsystems/pv_csv")) and live.is_absolute()
    # an absolute path (the simulator's run folder) is kept as it is
    cfg = tmp_path / "archiver.yaml"
    cfg.write_text(yaml.safe_dump({"archiver": {"module": "logic_devices.archiver",
                                                "archive_path": str(tmp_path / "pv")}}))
    assert th.archiver_archive_path(cfg) == tmp_path / "pv"
    assert th.archiver_archive_path(tmp_path / "missing.yaml") is None


# -------------------------------------------------------------------- groups
def _group(th, window=600, interval=10, unit="min", n=2):
    sources = [th.Source(f"S{i}", f"UNH:TEST:S{i}") for i in range(n)]
    return th.Group("G", sources, window, interval, unit)


def test_group_caps_points_by_coarsening_the_interval(th):
    g = th.Group("G", [th.Source("A", "X:A")], window=172800, interval=10)
    assert g.buffer.capacity <= th.MAX_POINTS and g.interval == pytest.approx(172800 / th.MAX_POINTS)
    with pytest.raises(ValueError):
        th.Group("G", [th.Source("A", "X:A")], time_unit="fortnight")


def test_arrays_pad_at_the_start_with_nan_and_keep_time_monotonic(th):
    g = _group(th)
    g.update("S0", 4.0)                     # S1 never connected
    for k in range(3):
        g.sample(NOON + 10 * k)
    rel, cols = g.arrays(NOON + 20)
    assert len(rel) == g.buffer.capacity == 60 and rel.dtype == np.float32
    assert np.all(np.isfinite(rel)) and np.all(np.diff(rel) > 0)    # no NaN or turn-back on x
    assert rel[-1] == 0 and rel[-3] == pytest.approx(-20 / 60)
    assert np.all(np.isnan(cols[0][:-3])) and list(cols[0][-3:]) == [4, 4, 4]
    assert np.all(np.isnan(cols[1]))                               # disconnected: nothing drawn


def test_gaps_and_disconnects_break_the_line(th):
    g = _group(th, n=1)
    g.update("S0", 1.0)
    g.sample(NOON)
    g.sample(NOON + 10)
    g.sample(NOON + 100)                    # the IOC was stalled: a gap
    t, v = g.buffer.ordered()
    assert list(t - NOON) == [0, 10, 20, 100] and math.isnan(v[0][2])
    g.update("S0", type("ca_nothing", (), {"ok": False})())        # disconnect
    g.sample(NOON + 110)
    assert math.isnan(g.buffer.ordered()[1][0][-1])


def test_backward_clock_step_forgets_the_future(th):
    g = _group(th, n=1)
    g.update("S0", 1.0)
    for k in range(5):
        g.sample(NOON + 10 * k)
    g.sample(NOON + 15)                     # the clock went back 25 s
    t, _ = g.buffer.ordered()
    assert list(t - NOON) == [0, 10, 15]
    # and the schedule follows the clock back
    g.next_due = NOON + 1000
    assert g.due(NOON + 20) and not g.due(NOON + 21)


def test_scale_converts_at_ingest(th):
    g = th.Group("P", [th.Source("Pump_Torr", "X:Pump_PI", scale=0.750062)], 600, 10)
    g.update("Pump_Torr", 2.0)
    g.sample(NOON)
    assert g.buffer.ordered()[1][0][-1] == pytest.approx(1.500124)


def test_backfill_from_synthetic_archive(th, tmp_path):
    g = th.Group("G", [th.Source("A", "UNH:T:A"), th.Source("B", "UNH:T:B", scale=2.0)],
                 window=600, interval=10)
    now = NOON
    # A archived every 30 s for the last 5 min, B once 400 s ago (older than max_hold)
    write_archive(tmp_path, "UNH:T:A", [(now - 300 + 30 * k, 4.0 + k) for k in range(10)])
    write_archive(tmp_path, "UNH:T:B", [(now - 400, 7.0)])
    loaded = g.backfill(tmp_path, now, max_hold=120)
    t, v = g.buffer.ordered()
    # starts at B's row (the earliest grid time with any data), ends one interval before now
    assert t[-1] == pytest.approx(now - 10) and t[0] == pytest.approx(now - 400)
    assert loaded == len(t) == 40
    a = dict(zip(np.round(t - now), v[0]))
    assert a[-300] == 4.0 and a[-290] == 4.0 and a[-270] == 5.0 and a[-10] == 13.0
    assert math.isnan(a[-310])                                     # before A's first row
    b = dict(zip(np.round(t - now), v[1]))
    assert b[-400] == 14.0 and b[-280] == 14.0 and math.isnan(b[-270])   # held 120 s, scaled
    assert g.latest["A"] == 13.0 and math.isnan(g.latest["B"])     # B is stale
    # the first live sample continues the grid at 'now'
    g.sample(now)
    rel, cols = g.arrays(now)
    assert rel[-1] == 0 and rel[-2] == pytest.approx(-10 / 60) and cols[0][-1] == 13.0


def test_backfill_with_no_archive_leaves_the_buffer_empty(th, tmp_path):
    g = _group(th)
    assert g.backfill(tmp_path / "nothing", NOON, 900) == 0 and g.buffer.count == 0


# -------------------------------------------------------------------- device
def _device(th, tmp_path, now):
    settings = yaml.safe_load(SETTINGS.read_text())["trend_history"]
    settings = dict(settings, backfill=False, archive_path=str(tmp_path),
                    restart_cache_dir=str(tmp_path / "cache"))      # never the lab's cache
    dev = th.Device("UNH:GEN:HIST", settings)
    dev.clock = lambda: now
    return dev


def test_device_publishes_every_configured_array(th, tmp_path):
    now = NOON
    write_archive(tmp_path, "UNH:GEN:CRYO:MAG:M1_TI", [(now - 3600 + 30 * k, 4.0) for k in range(120)])
    write_archive(tmp_path, "UNH:GEN:CRYO:VAC:Pump_PI", [(now - 600, 1.0)])
    write_archive(tmp_path, "UNH:GEN:CRYO:VAC:Pump_Unit", [(now - 7200, "mbar")])
    dev = _device(th, tmp_path, now)
    dev.backfill()
    recs = th._stub.builder.records
    settings = yaml.safe_load(SETTINGS.read_text())
    published = th.published_pvs("UNH:GEN:HIST", settings["trend_history"])
    # every published PV is a record of the device (the stub drops the prefix)
    assert {pv.removeprefix("UNH:GEN:HIST:") for pv in published} == set(recs) - {"MAN:trend_history_time"}
    time_ = recs["MAG:TIME"].value
    m1 = recs["MAG:M1_TI"].value
    assert len(time_) == len(m1) <= th.MAX_POINTS and recs["MAG:TIME"].EGU == "min"
    assert np.all(np.isfinite(time_)) and np.all(np.diff(time_) > 0)
    assert np.nanmax(m1) == 4.0 and np.count_nonzero(np.isfinite(m1)) == 300   # 1 h at 12 s
    assert recs["MAG:T_REF"].value == now
    assert recs["PRESS:Pump_Torr"].value[-1] == pytest.approx(0.750062)       # mbar -> Torr
    assert recs["SHELLS:TIME"].EGU == "min" and len(recs["SHELLS:TIME"].value) == 1920   # 2 days at 90 s
    assert recs["Hist_Backfilled"].value == dev.backfilled > 0
    # 33 + the magnet supply + the two vapour temperatures (Cell_PI was already
    # trended) + SIG (2026-12-16)
    assert recs["Hist_Sources"].value == 40
    assert {"MAGNET:FIELD", "MAGNET:CURRENT", "MAGNET:TIME"} <= set(recs)
    assert {"LEVEL:Magnet_LI", "LEVEL:Fridge_LI", "FLOW:SepFlow_SLM", "FLOW:LPump_SLM",
            "FLOW:RPump_SLM", "PRESS:Mano_PI", "PRESS:Pump_Torr_NOW", "PRESS:OVC_Torr_NOW"} <= set(recs)


# ---------------------------------------------------------------- units
def _unit_group(th):
    src = th.Source("Pump_Torr", "X:Pump_PI", egu="Torr", unit_pv="X:Pump_Unit", to="Torr")
    return th.Group("P", [src], 600, 10)


def test_unit_factor_converts_to_torr(th):
    assert th.unit_factor("mbar", "Torr") == pytest.approx(0.750062)
    assert th.unit_factor(" Torr ", "Torr") == 1.0
    assert th.unit_factor("Pa", "Torr") == pytest.approx(0.00750062)
    assert math.isnan(th.unit_factor("furlong", "Torr")) and math.isnan(th.unit_factor(None, "Torr"))


def test_live_unit_follows_the_unit_pv(th):
    g = _unit_group(th)
    g.update("Pump_Torr", 1000.0)
    assert math.isnan(g.latest["Pump_Torr"])          # unit not known yet: not shown
    g.set_unit("X:Pump_Unit", "mbar")
    assert g.latest["Pump_Torr"] == pytest.approx(750.062)
    g.set_unit("X:Pump_Unit", "Torr")                 # the controller switched to Torr
    g.update("Pump_Torr", 760.0)
    assert g.latest["Pump_Torr"] == 760.0
    g.set_unit("X:Pump_Unit", "Torr")
    g.set_unit("X:Other_Unit", "mbar")                # another gauge's unit: no effect
    assert g.latest["Pump_Torr"] == 760.0


def test_backfill_uses_the_unit_in_force_at_each_sample(th, tmp_path):
    g = _unit_group(th)
    now = NOON
    write_archive(tmp_path, "X:Pump_PI", [(now - 300 + 30 * k, 1000.0) for k in range(10)])
    write_archive(tmp_path, "X:Pump_Unit", [(now - 3000, "mbar"), (now - 150, "Torr")])
    g.backfill(tmp_path, now, max_hold=120)
    t, v = g.buffer.ordered()
    by_t = dict(zip(np.round(t - now), v[0]))
    assert by_t[-200] == pytest.approx(750.062) and by_t[-100] == 1000.0
    assert g.latest["Pump_Torr"] == 1000.0           # seeded in the last archived unit


def test_unit_set_days_ago_is_found_without_scanning_every_day(th, tmp_path):
    g = _unit_group(th)
    write_archive(tmp_path, "X:Pump_PI", [(NOON - 60, 1000.0)])
    write_archive(tmp_path, "X:Pump_Unit", [(NOON - 9 * 86400, "mbar")])     # 9 days back
    opened = []
    real_open = open

    def counting_open(path, *a, **k):
        opened.append(str(path))
        return real_open(path, *a, **k)

    import builtins
    builtins.open, saved = counting_open, builtins.open
    try:
        g.backfill(tmp_path, NOON, max_hold=120)
    finally:
        builtins.open = saved
    assert g.buffer.ordered()[1][0][-1] == pytest.approx(750.062)
    assert len(opened) < 20                          # not one open per day since 1970


def test_backfill_without_a_unit_archive_shows_nothing(th, tmp_path):
    g = _unit_group(th)
    write_archive(tmp_path, "X:Pump_PI", [(NOON - 60, 5.0)])
    g.backfill(tmp_path, NOON, max_hold=120)
    assert np.all(np.isnan(g.buffer.ordered()[1]))
    assert math.isnan(g.latest["Pump_Torr"])


def test_device_publishes_the_converted_reading(th, tmp_path):
    import asyncio
    dev = _device(th, tmp_path, NOON)
    dev._started = True
    press = next(g for g in dev.groups if g.name == "PRESS")
    src = next(s for s in press.sources if s.key == "Pump_Torr")
    dev._callback(press, src)(1013.25)
    dev._unit_callback("UNH:GEN:CRYO:VAC:Pump_Unit")("mbar")
    assert asyncio.run(dev.do_reads())
    recs = th._stub.builder.records
    assert recs["PRESS:Pump_Torr_NOW"].value == pytest.approx(760.0, abs=0.01)      # 1 atm
    assert recs["PRESS:Pump_Torr_NOW"].EGU == "Torr"


def test_device_samples_monitor_updates(th, tmp_path):
    import asyncio
    now = [NOON]
    dev = _device(th, tmp_path, NOON)
    dev.clock = lambda: now[0]
    dev._started = True                                   # no Channel Access in a unit test
    cb = dev._callback(dev.groups[0], dev.groups[0].sources[0])
    cb(4.25)
    assert asyncio.run(dev.do_reads())
    recs = th._stub.builder.records
    assert recs["MAG:M1_TI"].value[-1] == pytest.approx(4.25) and recs["Hist_Connected"].value == 1
    now[0] += 5                                           # not due yet: arrays unchanged
    assert asyncio.run(dev.do_reads()) and recs["MAG:T_REF"].value == NOON
    now[0] += 7
    cb(type("ca_nothing", (), {"ok": False})())
    asyncio.run(dev.do_reads())
    assert math.isnan(recs["MAG:M1_TI"].value[-1]) and recs["Hist_Connected"].value == 0
    assert recs["MAG:TIME"].value[-1] == 0 and recs["MAG:TIME"].value[-2] == pytest.approx(-0.2)
    assert recs["Hist_Status"].value == 1


def test_positive_only_group_publishes_zeros_as_gaps(th):
    # Elena Long (2026-10-24): readings <= 0 become gaps, so a log-scale
    # pressure plot never meets a 0 (which breaks Phoebus's log autoscale)
    groups = th.parse_groups({"groups": {"PRESS": {"positive_only": True, "sources": {"P": "X:P"}},
                                         "LIN": {"sources": {"V": "X:V"}}}})
    press, lin = groups
    assert press.positive_only and not lin.positive_only
    for value in (5.0, 0.0, -1.0, 7.0):
        press.update("P", value)
        lin.update("V", value)
        press.sample(press.buffer.last_time() + 12 if press.buffer.count else 1000.0)
        lin.sample(lin.buffer.last_time() + 12 if lin.buffer.count else 1000.0)
    _, (p,) = press.arrays(1100.0)
    _, (v,) = lin.arrays(1100.0)
    assert list(p[-4:][[0, 3]]) == [5.0, 7.0] and np.isnan(p[-3]) and np.isnan(p[-2])
    assert list(v[-4:]) == [5.0, 0.0, -1.0, 7.0]


def test_simulated_time_comes_from_the_time_pv(th, tmp_path):
    # Elena Long (2026-11-04): under the simulator the plots read in simulated
    # time (UNH:GEN:SIM:SIM_TIME), whatever the speed
    import asyncio
    settings = {"time_pv": "UNH:GEN:SIM:SIM_TIME", "archive_path": str(tmp_path), "channels": ["None"],
                "window": 3600, "interval": 12,
                "groups": {"MAG": {"sources": {"M1_TI": "UNH:GEN:CRYO:MAG:M1_TI"}}}}
    dev = th.Device("UNH:GEN:HIST", settings)
    assert dev.backfilled == 0 and not dev.groups[0].mark_gaps
    dev._started = True
    recs = th._stub.builder.records
    cb = dev._callback(dev.groups[0], dev.groups[0].sources[0])
    cb(300.0)
    assert asyncio.run(dev.do_reads()) and recs["MAG:T_REF"].value == 0.0   # no sim time yet
    for i, kelvin in enumerate((300.0, 250.0, 200.0)):
        cb(kelvin)
        dev._time_callback(NOON + 225.0 * i)          # 225 sim-s per tick, as at 225x
        asyncio.run(dev.do_reads())
    t = recs["MAG:TIME"].value
    v = recs["MAG:M1_TI"].value
    assert recs["MAG:T_REF"].value == NOON + 450.0
    assert list(v[-3:]) == [300.0, 250.0, 200.0]      # no NaN gaps between the ticks
    assert t[-1] == 0 and t[-2] == pytest.approx(-3.75) and t[-3] == pytest.approx(-7.5)


# ------------------------------------------------- sums and the baseline
def _sum_group(th, baseline=True):
    src = th.Source("H_mW", "X:L + X:R", scale=59.5, egu="mW", parts=("X:L", "X:R"), baseline=baseline)
    return th.Group("F", [src], 600, 10)


def test_sum_adds_its_parts_then_scales(th):
    g = _sum_group(th)
    g.update("H_mW", 4.0, part=0)
    assert math.isnan(g.latest["H_mW"])                    # NaN while any part is
    g.update("H_mW", 5.0, part=1)
    assert g.latest["H_mW"] == pytest.approx(9.0 * 59.5)
    g.sample(NOON)
    assert g.buffer.ordered()[1][0][-1] == pytest.approx(535.5)
    g.update("H_mW", type("ca_nothing", (), {"ok": False})(), part=1)   # a part drops out
    assert math.isnan(g.latest["H_mW"])


def test_sum_backfills_from_its_parts_archives(th, tmp_path):
    g = _sum_group(th)
    now = NOON
    write_archive(tmp_path, "X:L", [(now - 300 + 30 * k, 4.0) for k in range(10)])
    write_archive(tmp_path, "X:R", [(now - 200 + 30 * k, 6.0) for k in range(7)])
    g.backfill(tmp_path, now, max_hold=120)
    t, v = g.buffer.ordered()
    col = dict(zip(np.round(t - now), v[0]))
    # NaN until both parts have rows, so the history starts with R's first row
    assert t[0] == pytest.approx(now - 200) and -250 not in col
    assert col[-200] == pytest.approx(595.0) and col[-10] == pytest.approx(595.0)
    assert g.latest["H_mW"] == pytest.approx(595.0)       # until the monitors' first updates


def test_baseline_and_the_change_from_it(th):
    g = _sum_group(th)
    assert math.isnan(g.delta("H_mW")) and np.all(np.isnan(g.base_line("H_mW")))
    g.update("H_mW", 4.0, part=0)
    g.update("H_mW", 5.0, part=1)
    assert g.set_base_now("H_mW") == pytest.approx(535.5)
    g.update("H_mW", 6.0, part=1)                          # +1 slm: +59.5 mW
    assert g.delta("H_mW") == pytest.approx(59.5)
    line = g.base_line("H_mW")
    assert len(line) == g.buffer.capacity and np.all(line == np.float32(535.5))
    g.set_base("H_mW", float("nan"))
    assert math.isnan(g.delta("H_mW"))


def test_sum_settings_are_checked(th):
    with pytest.raises(ValueError, match="no pv or unit_pv"):
        th.parse_groups({"groups": {"F": {"sources": {"H": {"pvs": ["X:L"], "pv": "X:L"}}}}})
    with pytest.raises(ValueError, match="baseline is for sums"):
        th.parse_groups({"groups": {"F": {"sources": {"H": {"pv": "X:L", "baseline": True}}}}})
    (g,) = th.parse_groups({"groups": {"F": {"sources": {"H": {"pvs": ["X:L", "X:R"], "scale": 2}}}}})
    assert g.sources[0].parts == ("X:L", "X:R") and g.sources[0].pv == "X:L + X:R"


def test_boil_off_heat_is_the_total_roots_flow_only(th):
    """Elena Long (2026-12-08): heat from the total Roots flow, never the separator."""
    settings = yaml.safe_load(SETTINGS.read_text())["trend_history"]
    flow = next(g for g in th.parse_groups(settings) if g.name == "FLOW")
    heat = next(s for s in flow.sources if s.key == "Roots_mW")
    assert heat.parts == ("UNH:GEN:CRYO:FLOW:LEFT:LPump_SLM", "UNH:GEN:CRYO:FLOW:RIGHT:RPump_SLM")
    assert not any("SEP" in pv for pv in heat.parts)
    assert heat.scale == 59.5 and heat.egu == "mW" and heat.baseline


def test_device_serves_the_heat_and_its_baseline(th, tmp_path):
    import asyncio
    dev = _device(th, tmp_path, NOON)
    dev._started = True
    flow = next(g for g in dev.groups if g.name == "FLOW")
    heat = next(s for s in flow.sources if s.key == "Roots_mW")
    left, right = dev._callback(flow, heat, 0, heat.parts[0]), dev._callback(flow, heat, 1, heat.parts[1])
    left(4.0)
    right(5.0)
    assert asyncio.run(dev.do_reads())
    recs = th._stub.builder.records
    assert recs["FLOW:Roots_mW_NOW"].value == pytest.approx(535.5)
    assert recs["FLOW:Roots_mW"].value[-1] == pytest.approx(535.5)
    assert math.isnan(recs["FLOW:Roots_mW_DELTA"].value)
    recs["FLOW:Roots_mW_SET_BASE"].on_update(1)            # the Set baseline button
    assert recs["FLOW:Roots_mW_BASE"].value == pytest.approx(535.5)
    right(6.0)
    asyncio.run(dev.do_reads())
    assert recs["FLOW:Roots_mW_DELTA"].value == pytest.approx(59.5)
    assert np.all(recs["FLOW:Roots_mW_BASE_LINE"].value == np.float32(535.5))
    recs["FLOW:Roots_mW_BASE"].on_update(500.0)             # a typed baseline
    assert recs["FLOW:Roots_mW_DELTA"].value == pytest.approx(95.0)
    recs["FLOW:Roots_mW_SET_BASE"].on_update(0)             # only a 1 sets it
    assert flow.base["Roots_mW"] == pytest.approx(500.0)
    # every monitored PV is counted once, the Roots flows included
    assert recs["Hist_Sources"].value == len(th.monitored_pvs(dev.groups))


# ---------------------------------------------------------------- restart cache
# Elena Long (2026-12-09): the Polarization (POL) and magnet field (MAGNET)
# plots come back after a restart from a small cache of their own window,
# rewritten in place; nothing else changes.

def test_only_pol_and_magnet_use_the_restart_cache():
    cfg = yaml.safe_load(SETTINGS.read_text())["trend_history"]
    cached = {name for name, spec in cfg["groups"].items() if (spec or {}).get("restart_cache")}
    assert cached == {"POL", "MAGNET"}
    assert not Path(cfg["restart_cache_dir"]).is_absolute()          # under the data root


def _cache_device(th, tmp_path, now, **extra):
    settings = {"archive_path": str(tmp_path / "archive"), "channels": ["None"],
                "restart_cache_dir": str(tmp_path / "cache"), "window": 3600, "interval": 12,
                "groups": {"POL": {"restart_cache": True,
                                   "sources": {"P_FIT": "UNH:GEN:SSRF:FIT:P_FIT",
                                               "Q_FIT": "UNH:GEN:SSRF:FIT:Q_FIT"}},
                           "MAG": {"sources": {"M1_TI": "UNH:GEN:CRYO:MAG:M1_TI"}}}}
    settings.update(extra)
    (tmp_path / "archive").mkdir(exist_ok=True)
    dev = th.Device("UNH:GEN:HIST", dict(settings, backfill=False))
    dev.clock = lambda: now
    return dev


def test_restart_cache_round_trip_keeps_the_window_and_marks_the_gap(th, tmp_path):
    import asyncio
    dev = _cache_device(th, tmp_path, NOON)
    pol = dev.groups[0]
    for k in range(50):                                   # 10 min of samples, 12 s apart
        pol.update("P_FIT", 40.0 + k * 0.1)
        pol.update("Q_FIT", 10.0)
        pol.sample(NOON - 600 + 12 * k)
    dev._started = True
    assert asyncio.run(dev.do_reads())                    # first tick writes the cache
    path = tmp_path / "cache" / "POL.npz"
    assert path.exists() and not (tmp_path / "cache" / "MAG.npz").exists()   # only cached groups
    size = path.stat().st_size

    # "restart" 5 min later: a new device loads the window, the downtime is a gap
    later = NOON + 300
    dev2 = _cache_device(th, tmp_path, later)
    dev2.load_caches()
    g = dev2.groups[0]
    t, v = g.buffer.ordered()
    assert dev2.backfilled == g.buffer.count >= 50
    assert v[0][0] == pytest.approx(40.0) and v[1][0] == 10.0
    g.update("P_FIT", 45.0); g.update("Q_FIT", 11.0)
    g.sample(later)
    rel, cols = g.arrays(later)
    assert cols[0][-1] == 45.0 and np.isnan(cols[0][-2])           # the gap before 'now'

    # the cache is rewritten in place, one window: it does not grow
    for k in range(400):
        g.sample(later + 12 * (k + 1))
    dev2._cache_saved = -math.inf
    dev2.save_caches(later + 5000)
    assert path.stat().st_size <= size * 6 and len(list((tmp_path / "cache").iterdir())) == 1


def test_restart_cache_drops_samples_older_than_the_window(th, tmp_path):
    dev = _cache_device(th, tmp_path, NOON)
    pol = dev.groups[0]
    pol.update("P_FIT", 1.0); pol.update("Q_FIT", 2.0)
    pol.sample(NOON - 100)
    dev.save_caches(NOON)
    dev2 = _cache_device(th, tmp_path, NOON + 4000)                 # window is 3600 s
    dev2.load_caches()
    assert dev2.groups[0].buffer.count == 0


def test_restart_cache_ignores_a_foreign_or_missing_file(th, tmp_path):
    dev = _cache_device(th, tmp_path, NOON)
    dev.load_caches()                                               # no file yet
    assert dev.backfilled == 0
    (tmp_path / "cache").mkdir(exist_ok=True)
    (tmp_path / "cache" / "POL.npz").write_bytes(b"not a cache")
    dev.load_caches()
    assert dev.backfilled == 0
    other = _cache_device(th, tmp_path, NOON, groups={"POL": {"restart_cache": True, "sources": {
        "P_AREA": "UNH:GEN:SSRF:FIT:P_AREA"}}})
    other.groups[0].update("P_AREA", 3.0); other.groups[0].sample(NOON - 50)
    other.save_caches(NOON)                                         # a POL with other sources
    dev.load_caches()
    assert dev.backfilled == 0


def test_simulated_time_never_touches_the_restart_cache(th, tmp_path):
    dev = _cache_device(th, tmp_path, NOON, time_pv="UNH:GEN:SIM:SIM_TIME")
    assert dev.cache_dir is None
    dev.save_caches(NOON)
    assert not (tmp_path / "cache").exists()


def test_relative_cache_dir_is_under_the_data_root(th, monkeypatch, tmp_path):
    monkeypatch.setenv("GENESIS_DATA_ROOT", str(tmp_path / "data"))
    assert th.resolve_cache_dir("cache/trend_history") == (tmp_path / "data" / "cache" / "trend_history").resolve()
    assert th.resolve_cache_dir(str(tmp_path / "x")) == tmp_path / "x"


# ------------------------------------------------------ vapour-pressure temperature
# Elena Long (2026-12-10): the fridge thermometry plots show the vapour-pressure
# temperature (the readout's rule: Manometer-Hi above 5 Torr, Manometer-Lo
# below, the other when the picked one has none), live and back-filled.

HI_T, HI_K, LO_K = ("UNH:GEN:CRYO:CELL:Cell_PI", "UNH:GEN:CRYO:CELL:Cell_VapT",
                    "UNH:GEN:CRYO:VAC:LOW:Mano_VapT")


def _vapor_group(th):
    (g,) = th.parse_groups({"window": 3600, "interval": 10, "groups": {"FRIDGE": {"sources": {
        "VapT": {"vapor": {"hi_torr": HI_T, "hi_kelvin": HI_K, "lo_kelvin": LO_K}, "egu": "K"}}}}})
    return g


def test_fridge_group_has_the_vapour_temperature():
    cfg = yaml.safe_load(SETTINGS.read_text())["trend_history"]
    assert cfg["groups"]["FRIDGE"]["sources"]["VapT"]["vapor"] == {
        "hi_torr": HI_T, "hi_kelvin": HI_K, "lo_kelvin": LO_K}


def test_vapour_source_live_follows_the_readout_rule(th):
    from genesis_common.its90_helium import choose_vapor
    g = _vapor_group(th)
    (s,) = g.sources
    assert s.vapor and s.parts == (HI_T, HI_K, LO_K) and s.has_now
    for hi_torr, hi_k, lo_k in ((68.9, 2.446, float("nan")), (3.0, 1.70, 1.62), (3.0, 1.70, float("nan")),
                                (8.0, float("nan"), 1.95), (float("nan"), float("nan"), float("nan"))):
        for i, v in enumerate((hi_torr, hi_k, lo_k)):
            g.update("VapT", v, i)
        want = choose_vapor(hi_torr, hi_k, lo_k)[0]
        got = g.latest["VapT"]
        assert (math.isnan(want) and math.isnan(got)) or got == want


def test_vapour_source_backfills_sample_by_sample(th, tmp_path):
    now = NOON
    # Manometer-Hi above 5 Torr for the first half hour, then below
    write_archive(tmp_path, HI_T, [(now - 3600, 40.0), (now - 1800, 3.0)])
    write_archive(tmp_path, HI_K, [(now - 3600, 2.30), (now - 1800, 1.75)])
    write_archive(tmp_path, LO_K, [(now - 1800, 1.60)])               # Lo only in range later
    g = _vapor_group(th)
    assert g.backfill(tmp_path, now, 7200) > 0
    t, v = g.buffer.ordered()
    early, late = v[0][t < now - 1800], v[0][t >= now - 1800]
    assert np.all(early == 2.30)                                      # Hi above 5 Torr
    assert np.all(late == 1.60)                                       # Lo below
    assert g.latest["VapT"] == 1.60


def test_vapor_column_matches_choose_vapor(th):
    from genesis_common.its90_helium import choose_vapor
    nan = float("nan")
    rows = [(68.9, 2.4, nan), (3.0, 1.7, 1.6), (3.0, 1.7, nan), (8.0, nan, 1.9), (nan, nan, 1.5), (nan, nan, nan)]
    cols = [np.asarray(c, float) for c in zip(*rows)]
    got = th.vapor_column(*cols)
    for r, value in zip(rows, got):
        want = choose_vapor(*r)[0]
        assert (math.isnan(want) and math.isnan(value)) or value == want


# ------------------------------------------------- back-fill from archive_2
# Elena Long, 2026-12-15: since Ben's PR #6 the cryo archiver does not run;
# archive_2 is the only recorder and the Panopticon's trends refill from it.
def write_archive_2(folder: Path, name: str, pvs, rows):
    """rows: (epoch seconds, [value per pv]) -- written like archive_2's CSVWriter:
    a 'timestamp_utc' header, UTC ISO stamps with milliseconds and a 'Z', and an
    empty cell for a value it could not record."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["timestamp_utc", *pvs])
        for t, values in rows:
            stamp = datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds")
            w.writerow([stamp.replace("+00:00", "Z"), *values])
    return path


def test_archive_2_times_are_utc(th):
    t = th.parse_archive_2_time("2026-06-17T16:00:00.250Z")
    assert t == datetime(2026, 6, 17, 16, 0, 0, 250000, tzinfo=timezone.utc).timestamp()
    assert th.parse_archive_2_time("garbled") is None
    assert th.parse_archive_2_time("2026-06-17T16:00:00") is None      # no zone: not archive_2's


def test_backfill_from_archive_2_holds_each_minute_row(th, tmp_path):
    now = NOON
    rows = [(now - 600 + 60 * k, [4.0 + k, "" if k == 5 else 2.0]) for k in range(10)]
    write_archive_2(tmp_path / "cryo", "cryo_a.csv", ["UNH:TEST:S0", "UNH:TEST:S1"], rows)
    g = _group(th)
    loaded = g.backfill(th.Archive2([tmp_path / "cryo"]), now, max_hold=900)
    t, v = g.buffer.ordered()
    by_t = dict(zip(np.round(t - now), zip(v[0], v[1])))
    assert loaded > 0
    assert by_t[-590] == (4.0, 2.0) and by_t[-550] == (4.0, 2.0)      # held over the 10 s grid
    assert by_t[-540] == (5.0, 2.0)
    assert by_t[-60][0] == 13.0
    assert by_t[-300][0] == 9.0 and math.isnan(by_t[-300][1])          # an empty cell is a gap
    assert g.latest["S0"] == 13.0                                       # seeds the live value


def test_archive_2_merges_with_the_old_archiver_and_across_starts(th, tmp_path):
    now = NOON
    old = tmp_path / "old"
    old.mkdir()
    write_archive(old, "UNH:TEST:S0", [(now - 3000, 1.0)])             # before the switch
    write_archive_2(tmp_path / "cryo", "cryo_1.csv", ["UNH:TEST:S0"], [(now - 1800, [2.0])])
    write_archive_2(tmp_path / "cryo", "cryo_2.csv", ["UNH:TEST:S0"], [(now - 600, [3.0])])
    t, text = th.read_archive_text((th.Archive2([tmp_path / "cryo"]), old), "UNH:TEST:S0",
                                   now - 3600, now)
    assert list(np.round(t - now)) == [-3000, -1800, -600] and text == ["1.0", "2.0", "3.0"]


def test_archive_2_file_last_written_before_the_window_is_not_opened(th, tmp_path):
    now = NOON
    path = write_archive_2(tmp_path / "cryo", "cryo_old.csv", ["UNH:TEST:S0"], [(now - 900, [5.0])])
    os.utime(path, (now - 7200, now - 7200))
    t, _ = th.Archive2([tmp_path / "cryo"]).text("UNH:TEST:S0", now - 3600, now)
    assert len(t) == 0
    os.utime(path, (now - 60, now - 60))
    t, _ = th.Archive2([tmp_path / "cryo"]).text("UNH:TEST:S0", now - 3600, now)
    assert len(t) == 1


def test_archive_2_unit_converts_the_refilled_pressure(th, tmp_path):
    now = NOON
    rows = [(now - 7200, [1000.0, "mbar"])] + [(now - 300 + 60 * k, [1000.0, "Torr" if k >= 3 else "mbar"])
                                               for k in range(5)]
    write_archive_2(tmp_path / "cryo", "cryo_a.csv", ["X:Pump_PI", "X:Pump_Unit"], rows)
    g = _unit_group(th)
    g.backfill(th.Archive2([tmp_path / "cryo"]), now, max_hold=120)
    t, v = g.buffer.ordered()
    by_t = dict(zip(np.round(t - now), v[0]))
    assert by_t[-200] == pytest.approx(750.062) and by_t[-100] == 1000.0
    # a window starting between rows still finds the unit in force at its start
    ut, utext = th.read_unit_archive(th.Archive2([tmp_path / "cryo"]), "X:Pump_Unit", now - 290, now)
    assert utext[0] == "mbar" and ut[0] == now - 300


def test_device_reads_archive_2_under_the_data_root(th, monkeypatch, tmp_path):
    monkeypatch.setenv("GENESIS_DATA_ROOT", str(tmp_path / "data"))
    settings = {"channels": ["None"], "archive_2": ["cryo", "magnet"], "backfill": False,
                "window": 3600, "interval": 12,
                "groups": {"MAG": {"sources": {"M1_TI": "UNH:GEN:CRYO:MAG:M1_TI"}}}}
    dev = th.Device("UNH:GEN:HIST", settings)
    assert isinstance(dev.archive_path, th.Archive2)
    assert dev.archive_path.folders == [tmp_path / "data" / "cryo", tmp_path / "data" / "magnet"]


def test_archive_2_records_every_trended_pv_the_cache_does_not_keep(th):
    """The lab settings refill from archive_2, and archive_2 records every PV
    (and unit PV) the refilled groups plot."""
    cfg = yaml.safe_load(SETTINGS.read_text())["trend_history"]
    assert set(cfg["archive_2"]) == {"cryo", "magnet", "microwave"}
    recorded = set()
    for sub in cfg["archive_2"]:
        recorded |= set(yaml.safe_load((ROOT / "archive_2" / sub / "pvs.yaml").read_text())["pvs"])
    missing = {f"{g.name}: {pv}" for g in th.parse_groups(cfg) if not g.restart_cache
               for s in g.sources for pv in set(s.monitored) | ({s.unit_pv} - {None, ""})
               if pv not in recorded}
    assert not missing, sorted(missing)
