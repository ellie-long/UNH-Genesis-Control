"""Load an earlier calibration on the fitter screen (Ells, 2026-12-21).

Getting back an earlier calibration took copying its file under a newer name
and restarting the fitter.  The fitter now lists the newest saved
calibrations for its material and loads the one whose row is written to
LOAD_CONSTANTS_CMD, at once; a restart keeps whichever is newer, the last
Load or the last Update Constants.  The calibration files are never changed.

The fitter module is imported only under the softioc stand-in and removed
again afterwards (as in test_fitter_constants_age.py).
"""

import contextlib
import importlib
import json
import sys
import threading
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import pytest

from cooldown_sim.testing import softioc_stub
from online_fitter import constants_store as CS

MOD = "online_fitter.epics_run"
ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def fitter_module():
    saved = sys.modules.pop(MOD, None)
    try:
        with softioc_stub.installed():
            yield importlib.import_module(MOD)
    finally:
        sys.modules.pop(MOD, None)
        if saved is not None:
            sys.modules[MOD] = saved


def _save(directory, P, when, material="d-butanol", scale=2.2e-4):
    return CS.save(directory, {"material": material, "CC": 155.0, "params": {"scale": scale, "phase": 0.01}},
                   {"P": P, "r": 2.1, "CC": 155.0}, now=when)


def test_recent_lists_newest_first_for_one_material(tmp_path):
    a = _save(tmp_path, 46.8, 1_700_000_000.0)
    b = _save(tmp_path, -0.58, 1_700_000_600.0)
    _save(tmp_path, 10.0, 1_700_001_200.0, material="ND3")
    (tmp_path / "fitter_constants_29990101T000000Z.json").write_text("not json")
    found = CS.recent(tmp_path, "d-butanol")
    assert [p for p, _d in found] == [b, a]
    assert CS.recent(tmp_path, "d-butanol", limit=1)[0][0] == b
    assert CS.newest(tmp_path, "d-butanol")[0] == b
    assert len(CS.recent(tmp_path, limit=None)) == 3
    assert CS.recent(tmp_path / "missing") == []


def test_summary_line():
    doc = {"fitted_local": "2026-12-20T16:06:05-05:00", "reference": {"P": 46.8, "r": 2.1582, "CC": 155.4},
           "constants": {"params": {"scale": 2.228e-4, "phase": 0.005}}}
    line = CS.summary(doc)
    assert line.startswith("2026-12-20 16:06:05")
    for part in ("P +46.80 %", "r 2.1582", "CC 155.4", "scale +0.000223", "phase +0.3 deg"):
        assert part in line, part
    assert "P ? %" in CS.summary({})


def test_startup_prefers_the_newer_of_a_load_and_an_update(tmp_path):
    good = _save(tmp_path, 46.8, 1_700_000_000.0)
    bad = _save(tmp_path, -0.58, 1_700_000_600.0)
    assert CS.startup_choice(tmp_path, "d-butanol") == (bad, json.loads(bad.read_text()), False)
    CS.select(tmp_path, good, now=1_700_000_700.0)                   # loaded by hand after the bad fit
    path, doc, by_hand = CS.startup_choice(tmp_path, "d-butanol")
    assert (path, by_hand) == (good, True)
    newer = _save(tmp_path, -40.0, 1_700_000_800.0)                  # a later Update Constants wins
    assert CS.startup_choice(tmp_path, "d-butanol")[0::2] == (newer, False)
    # the selection is not a calibration, and the calibrations never change
    assert all(p.name != CS.SELECTED for p, _d in CS.recent(tmp_path, limit=None))
    assert json.loads(good.read_text())["reference"]["P"] == 46.8
    assert CS.startup_choice(tmp_path, "ND3") == (None, None, False)


def _interface(mod, tmp_path):
    iface = mod.FitterEpicsInterface.__new__(mod.FitterEpicsInterface)
    iface.pvs = {}
    iface._create_pvs()
    loaded = []
    engine = SimpleNamespace(material="d-butanol", const_source="fit",
                             import_constants=lambda c: loaded.append(c),
                             constants_snapshot=lambda: {"constants": {"source": "imported"}},
                             set_material=lambda m: None)
    iface.holder = SimpleNamespace(engine=engine, state=object())
    iface.constants_dir = str(tmp_path)
    iface._update_lock = threading.Lock()
    iface._ready = lambda: True
    return iface, loaded


def test_load_a_listed_calibration_at_once(tmp_path):
    good = _save(tmp_path, 46.8, 1_700_000_000.0)
    _save(tmp_path, -0.58, 1_700_000_600.0)
    with fitter_module() as mod:
        iface, loaded = _interface(mod, tmp_path)
        v = lambda name: iface.pvs[name].get()
        iface._reload_constants()                                     # at start: the newest
        assert "P -0.58 %" in v("CONSTANTS_ROW0") and v("CONSTANTS_ROW0").endswith("<< in use")
        assert "P +46.80 %" in v("CONSTANTS_ROW1") and v("CONSTANTS_ROW2") == ""
        iface._on_load_constants(1, "LOAD_CONSTANTS_CMD")             # the good one
        assert loaded[-1]["params"]["scale"] == 2.2e-4
        assert v("CONSTANTS_TIME") == pytest.approx(1_700_000_000.0)  # its own fit time
        assert v("CONSTANTS_ROW1").endswith("<< in use") and not v("CONSTANTS_ROW0").endswith("<< in use")
        assert v("CALIBRATED") == 1 and v("LOAD_CONSTANTS_CMD") == -1
        assert "Loaded the calibration" in v("WARNING") and good.name in v("WARNING")
        # and a restart keeps it
        assert CS.startup_choice(tmp_path, "d-butanol")[0] == good


def test_load_refusals(tmp_path):
    _save(tmp_path, 46.8, 1_700_000_000.0)
    with fitter_module() as mod:
        iface, loaded = _interface(mod, tmp_path)
        v = lambda name: iface.pvs[name].get()
        iface._list_constants()
        iface._on_load_constants(5, "LOAD_CONSTANTS_CMD")             # an empty row
        assert loaded == [] and "no saved calibration in row 6" in v("WARNING")
        iface._update_lock.acquire()                                  # Update Constants running
        iface._on_load_constants(0, "LOAD_CONSTANTS_CMD")
        assert loaded == [] and "Update Constants is running" in v("WARNING")
        iface._update_lock.release()
        iface.holder.engine.material = "ND3"                          # another material's file
        iface._on_load_constants(0, "LOAD_CONSTANTS_CMD")
        assert loaded == [] and "not a ND3 calibration" in v("WARNING")
        iface._on_load_constants(-1, "LOAD_CONSTANTS_CMD")            # the idle value does nothing
        assert loaded == []
        assert not iface._update_lock.locked()


def test_fitter_screen_has_the_saved_calibrations_card():
    import importlib.util
    spec = importlib.util.spec_from_file_location("card", ROOT / "tools" / "fitter_saved_constants_card.py")
    card = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card)
    text = card.SCREEN.read_text(encoding="utf-8")
    assert card.apply() is False and card.SCREEN.read_text(encoding="utf-8") == text   # current
    root = ET.parse(card.SCREEN).getroot()
    widgets = {w.findtext("name"): w for w in root.iter("widget")}
    with fitter_module() as mod:
        rows = mod.CONSTANTS_ROWS
    for i in range(rows):
        assert widgets[f"Saved_Constants_Row{i}"].findtext("pv_name") == f"ca://$(P):CONSTANTS_ROW{i}"
        action = widgets[f"Saved_Constants_Load{i}"].find(".//action[@type='write_pv']")
        assert action.findtext("pv_name") == "ca://$(P):LOAD_CONSTANTS_CMD" and action.findtext("value") == str(i)
    height = int(root.findtext("height"))
    for w in root.iter("widget"):
        if w.findtext("y") is not None:
            assert int(w.findtext("y")) + int(w.findtext("height")) <= height, w.findtext("name")
