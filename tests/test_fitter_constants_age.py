"""The fitter's constants update time and age (Ells, 2026-12-16).

The fitter module is imported only under the softioc stand-in, and removed
from sys.modules again afterwards, so other tests import it fresh (the
stand-in does not evict online_fitter on its own)."""

import contextlib
import importlib
import json
import sys
from types import SimpleNamespace

import pytest

from cooldown_sim.testing import softioc_stub
from online_fitter import constants_store as CS

MOD = "online_fitter.epics_run"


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


@pytest.mark.parametrize("seconds, text", [
    (None, ""), (float("nan"), ""), (-5, ""), (0, "<1 min"), (59, "<1 min"), (60, "1 min"),
    (59 * 60 + 59, "59 min"), (3600, "1 h 00 min"), (3 * 3600 + 5 * 60, "3 h 05 min"),
    (86400 + 4 * 3600 + 30, "1 d 4 h"),
])
def test_age_text(seconds, text):
    with fitter_module() as mod:
        assert mod.constants_age_text(seconds) == text


def test_time_text():
    with fitter_module() as mod:
        assert mod.constants_time_text(0) == "never"
        assert len(mod.constants_time_text(1.7e9)) == len("2026-12-16 12:00:00")


def test_a_saved_calibration_knows_when_it_was_fitted(tmp_path):
    path = CS.save(tmp_path, {"material": "d-butanol"}, {"P": 1.0}, now=1_800_000_000.0)
    doc = json.loads(path.read_text())
    assert CS.fitted_time(doc) == pytest.approx(1_800_000_000.0)
    assert CS.fitted_time({}) is None and CS.fitted_time({"fitted_utc": "junk"}) is None


def test_ioc_reports_when_the_constants_were_updated(tmp_path):
    with fitter_module() as mod:
        iface = mod.FitterEpicsInterface.__new__(mod.FitterEpicsInterface)
        iface.pvs = {}
        iface._create_pvs()
        engine = SimpleNamespace(material="d-butanol", const_source="fit",
                                 import_constants=lambda c: None,
                                 constants_snapshot=lambda: {"constants": {"source": "imported"}},
                                 set_material=lambda m: None)
        iface.holder = SimpleNamespace(engine=engine, state=None)
        v = lambda name: iface.pvs[name].get()
        assert v("CONSTANTS_TS") == "never" and v("CONSTANTS_AGE") == "" and v("CONSTANTS_TIME") == 0
        # the saved calibration reloaded at start: its fit time, not the start time
        CS.save(tmp_path, {"material": "d-butanol"}, {}, now=1_800_000_000.0)
        iface.constants_dir = str(tmp_path)
        iface._reload_constants()
        assert v("CONSTANTS_TIME") == pytest.approx(1_800_000_000.0)
        assert v("CONSTANTS_TS") == mod.constants_time_text(1_800_000_000.0)
        iface._publish_constants_age(now=1_800_000_000.0 + 2 * 3600 + 7 * 60)
        assert v("CONSTANTS_AGE") == "2 h 07 min"
        # a material change drops the calibration: never again until an update
        iface._set_constants_time(0)
        assert v("CONSTANTS_TS") == "never" and v("CONSTANTS_AGE") == ""


def test_update_constants_and_material_change_set_the_time():
    import inspect
    with fitter_module() as mod:
        src = inspect.getsource(mod.FitterEpicsInterface)
    worker = src.split("def _update_constants_worker", 1)[1].split("\n    def ", 1)[0]
    assert "self._set_constants_time(time.time())" in worker
    material = src.split('"Material changed; Update Constants required"', 1)[0].rsplit("def ", 1)[1]
    assert "self._set_constants_time(0)" in material
    assert "self._publish_constants_age()" in src.split("def _watch_engine", 1)[1].split("\n    def ", 1)[0]
