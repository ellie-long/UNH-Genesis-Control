"""The vapour-pressure temperature comes from whichever manometer is in range.

Ells (2026-12-08): Manometer-Lo (10 Torr full scale) reads NaN above its
range, and the Panopticon then showed no vapour-pressure temperature at all
while Manometer-Hi read 34-69 Torr.  Now Manometer-Hi publishes its own
ITS-90 temperature (Cell_VapT), and the screens pick the gauge the way the
old DAQ did: Manometer-Hi above 5 Torr, Manometer-Lo below, and the other
gauge when the picked one has no reading.
"""

import importlib.util
import math
import sys
import types
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import pytest

from genesis_common import its90_helium as he

ROOT = Path(__file__).resolve().parents[1]
BOB = ROOT / "gui" / "genesis_panopticon.bob"
NAN = float("nan")


def generator():
    spec = importlib.util.spec_from_file_location("make_panopticon_vapor", ROOT / "tools" / "make_panopticon.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------- the rule

@pytest.mark.parametrize("hi_torr, hi_k, lo_k, expected", [
    (68.9, 2.446, NAN, (2.446, "Hi")),     # today: Manometer-Lo over range
    (34.1, 2.12, NAN, (2.12, "Hi")),
    (8.0, 1.95, 1.951, (1.95, "Hi")),       # above the switch: Hi, even with Lo reading
    (2.0, 1.66, 1.661, (1.661, "Lo")),      # below the switch: Lo
    (0.12, NAN, 1.0, (1.0, "Lo")),
    (2.0, 1.66, NAN, (1.66, "Hi")),         # Lo broken below the switch: Hi rather than nothing
    (68.9, NAN, 1.9, (1.9, "Lo")),          # Hi has no temperature: Lo rather than nothing
    (NAN, NAN, 1.2, (1.2, "Lo")),           # Hi disconnected
    (NAN, NAN, NAN, (NAN, "")),             # neither
])
def test_choose_vapor(hi_torr, hi_k, lo_k, expected):
    kelvin, source = he.choose_vapor(hi_torr, hi_k, lo_k)
    assert source == expected[1]
    assert (math.isnan(kelvin) and math.isnan(expected[0])) or kelvin == pytest.approx(expected[0])


def test_switch_is_the_old_daqs_5_torr_in_both_places():
    assert he.SWITCH_TORR == 5.0
    assert generator().VAPOR_SWITCH_TORR == he.SWITCH_TORR


def _jython_namespace(pv_values):
    """Run the Panopticon's script text under CPython, with PVUtil stubbed."""
    class PVUtil:
        @staticmethod
        def getDouble(pv):
            if pv is None:                       # disconnected
                raise RuntimeError("no value")
            return pv

    script_mod = types.ModuleType("org.csstudio.display.builder.runtime.script")
    script_mod.PVUtil = PVUtil
    script_mod.ScriptUtil = SimpleNamespace(findWidgetByName=lambda *a: None)
    names = ["org", "org.csstudio", "org.csstudio.display", "org.csstudio.display.builder",
             "org.csstudio.display.builder.runtime"]
    saved = {n: sys.modules.get(n) for n in names + [script_mod.__name__]}
    for n in names:
        sys.modules[n] = types.ModuleType(n)
    sys.modules[script_mod.__name__] = script_mod
    return saved, {"pvs": pv_values, "math": math}


def test_the_screen_rule_matches_choose_vapor():
    gen = generator()
    values = (NAN, 0.12, 2.0, 4.99, 5.0, 5.01, 8.0, 68.9)
    temps = (NAN, 1.0, 2.446)
    ns = {"math": math, "PVUtil": SimpleNamespace(getDouble=float)}
    exec(gen.VAPOR_RULE_PY, ns)
    for p in values:
        for hi in temps:
            for lo in temps:
                want = he.choose_vapor(p, hi, lo)
                got = ns["choose_vapor"](p, hi, lo)
                assert got[1] == want[1], (p, hi, lo)
                assert (math.isnan(got[0]) and math.isnan(want[0])) or got[0] == want[0]


@pytest.mark.parametrize("pvs, text", [
    ([68.9, 2.44614, NAN], "2.446 K (Hi)"),
    ([2.0, 1.66, 1.6612], "1.661 K (Lo)"),
    ([None, None, 1.2], "1.200 K (Lo)"),          # Manometer-Hi's IOC down
    ([68.9, 2.44614, None], "2.446 K (Hi)"),      # Manometer-Lo's IOC down
    ([None, None, None], "no reading"),
])
def test_readout_script_shows_the_temperature_and_its_gauge(pvs, text):
    gen = generator()
    saved, ns = _jython_namespace(pvs)
    shown = {}
    ns["widget"] = SimpleNamespace(setPropertyValue=lambda k, v: shown.__setitem__(k, v))
    try:
        exec(gen.VAPOR_READOUT_SCRIPT, ns)
    finally:
        for n, m in saved.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m
    assert shown["text"] == text


# ---------------------------------------------------------------- the screen

def _widgets():
    return {w.findtext("name"): w for w in ET.parse(BOB).getroot().iter("widget")}


def test_panopticon_readout_reads_both_gauges_even_with_one_disconnected():
    gen = generator()
    w = _widgets()["VaporTemp_Value"]
    script = w.find("scripts/script")
    assert script.get("check_connections") == "false"
    assert [p.text for p in script.findall("pv_name")] == [f"ca://{pv}" for pv in gen.VAPOR_PVS]
    assert gen.VAPOR_PVS == ("UNH:GEN:CRYO:CELL:Cell_PI", "UNH:GEN:CRYO:CELL:Cell_VapT",
                             "UNH:GEN:CRYO:VAC:LOW:Mano_VapT")
    assert "choose_vapor" in script.findtext("text")


def test_fridge_fill_uses_the_same_choice():
    gen = generator()
    script = _widgets()["Fridge_LHe_Fill"].find("scripts/script")
    assert script.get("check_connections") == "false"
    pvs = [p.text for p in script.findall("pv_name")]
    assert pvs[:3] == [f"ca://{pv}" for pv in gen.VAPOR_PVS]
    text = script.findtext("text")
    assert "def choose_vapor" in text and "pvs[i + 3]" in text


# ---------------------------------------------------------------- Manometer-Hi's IOC

def test_vapor_readings_converts_torr_and_reports_why():
    out = he.vapor_readings("Cell", 68.9, "OK")
    assert out["Cell_VapT"] == pytest.approx(2.4461, abs=1e-4)
    assert out["Cell_VapPhase"] == "He-I normal"
    assert out["Cell_VapStatus"] == "OK"
    bad = he.vapor_readings("Cell", NAN, "NAK 8")
    assert math.isnan(bad["Cell_VapT"]) and bad["Cell_VapStatus"] == "NAK 8"
    high = he.vapor_readings("Cell", 1500.0, "OK")
    assert math.isnan(high["Cell_VapT"]) and high["Cell_VapStatus"].startswith("P above scale")
    pa = he.vapor_readings("Cell", 68.9 * he.TORR_TO_PA, "OK", "Pa")
    assert pa["Cell_VapT"] == pytest.approx(out["Cell_VapT"])


def test_manometer_hi_publishes_its_vapor_temperature():
    pytest.importorskip("softioc")
    from target_ioc.instruments import mks902b

    fake = SimpleNamespace(settings={"vapor_pressure": True},
                           t=SimpleNamespace(read_pressure=lambda: (68.9, "OK")))
    fake._wants_vapor = lambda: mks902b.Device._wants_vapor(fake)
    out = mks902b.Device.read_all(fake, "Cell", 0)
    assert out["Cell_PI"] == 68.9
    assert out["Cell_VapT"] == pytest.approx(2.4461, abs=1e-4)
    fake.settings = {}
    assert "Cell_VapT" not in mks902b.Device.read_all(fake, "Cell", 0)


def test_lab_settings_turn_it_on_and_archive_it():
    import yaml
    cfg = yaml.safe_load((ROOT / "configs/target_physical/mks902b/settings.yaml").read_text())
    assert cfg["mks902b"]["vapor_pressure"] is True
    assert {"Cell_VapT", "Cell_VapPhase", "Cell_VapStatus"} <= set(cfg["mks902b"]["records"])
    archived = yaml.safe_load((ROOT / "configs/target_physical/archiver/settings.yaml").read_text())
    text = str(archived)
    assert "UNH:GEN:CRYO:CELL:Cell_VapT" in text
