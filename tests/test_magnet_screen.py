"""gui/genesis_magnet.bob (tools/make_magnet_screen.py) and the Panopticon's magnet card.

Every magnet PV on the screens must be one the magnet IOC serves; the switch,
MATCH and outage commands ask first (review issue 14); RAMP and HOLD do not
(Elena Long, 2026-11-04).
"""

import importlib
import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

from cooldown_sim import phoebus
from cooldown_sim.testing import softioc_stub

ROOT = Path(__file__).resolve().parents[1]
BOB = ROOT / "gui" / "genesis_magnet.bob"
PANOPTICON = ROOT / "gui" / "genesis_panopticon.bob"
SETTINGS = ROOT / "configs" / "magnet_physical" / "ips120" / "settings.yaml"
HIST_SETTINGS = ROOT / "configs" / "target_physical" / "trend_history" / "settings.yaml"


def _generator():
    spec = importlib.util.spec_from_file_location("make_magnet_screen", ROOT / "tools" / "make_magnet_screen.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def magnet_pvs() -> set[str]:
    """The PVs magnet_ioc.device creates (built by its own code, no supply)."""
    settings = yaml.safe_load(SETTINGS.read_text(encoding="utf-8"))["ips120"]
    with softioc_stub.installed():
        mod = importlib.import_module("magnet_ioc.device")
        dev = mod.Device("UNH:GEN:MAG", settings)
        return {f"UNH:GEN:MAG:{name}" for name in dev.pvs}


def history_pvs() -> set[str]:
    cfg = yaml.safe_load(HIST_SETTINGS.read_text(encoding="utf-8"))
    with softioc_stub.installed():
        mod = importlib.import_module("logic_devices.trend_history")
        return set(mod.published_pvs(cfg["general"]["prefix"], cfg["trend_history"]))


def test_committed_screen_is_current():
    assert BOB.read_text(encoding="utf-8") == _generator().build(), \
        "regenerate: python tools/make_magnet_screen.py"


def test_magnet_pvs_on_both_screens_are_served():
    served = magnet_pvs()
    for bob in (BOB, PANOPTICON):
        pvs = set(re.findall(r"ca://(UNH:GEN:MAG:[A-Za-z0-9:_]+)", bob.read_text(encoding="utf-8")))
        assert pvs, bob
        assert not pvs - served, (bob.name, sorted(pvs - served))
    trended = set(re.findall(r"ca://(UNH:GEN:HIST:MAGNET:[A-Za-z0-9_]+)", BOB.read_text(encoding="utf-8")))
    assert trended and trended <= history_pvs()
    # the trend group follows the IOC's PVs
    groups = yaml.safe_load(HIST_SETTINGS.read_text(encoding="utf-8"))["trend_history"]["groups"]
    assert {s["pv"] for s in groups["MAGNET"]["sources"].values()} <= served


def test_which_commands_ask_first():
    # Ells (2026-12-14): RAMP, HOLD, TO ZERO, heater ON and heater OFF act at
    # once; MATCH asks only when the supply and the persistent current differ;
    # the outage button and the chart's Clear still ask; Mode and R24 do not
    root = ET.parse(BOB).getroot()
    buttons = {}
    for w in root.iter("widget"):
        for a in w.iter("action"):
            if a.get("type") == "write_pv":
                buttons.setdefault(a.findtext("pv_name").removeprefix("ca://UNH:GEN:MAG:"), []).append(w)
    assert set(buttons) == {"RAMP", "TO_ZERO", "HOLD", "HEATER_ON_CMD", "HEATER_OFF_CMD", "MATCH",
                            "OUTAGE", "CAL_CLEAR", "CAL_FIT"}   # + the fringe chart (2026-11-06)
    asks = lambda w: w.findtext("show_confirm_dialog") == "true"   # noqa: E731
    for name, ws in buttons.items():
        if name != "MATCH":
            assert len(ws) == 1 and asks(ws[0]) == (name in ("OUTAGE", "CAL_CLEAR")), name
    # MATCH: two buttons in one place, the asking one shown unless already matched
    by_name = {w.findtext("name"): w for w in buttons["MATCH"]}
    loud, quiet = by_name["MatchButton"], by_name["MatchButtonMatched"]
    assert asks(loud) and not asks(quiet)
    assert [loud.findtext(k) for k in "xy"] == [quiet.findtext(k) for k in "xy"]
    assert loud.findtext("visible") == "true" and quiet.findtext("visible") == "false"
    for w, shows in ((loud, "false"), (quiet, "true")):
        rule = w.find("rules/rule")
        assert rule.findtext("pv_name") == "ca://UNH:GEN:MAG:CURRENT_DIFFERENCE"
        assert rule.find("exp").get("bool_exp") == "pv0 <= 0.0005 && pv0 >= -0.0005"
        assert rule.findtext("exp/value") == shows
    for combo in ("ExpertMode", "IgnoreInductance"):
        w = next(w for w in root.iter("widget") if w.findtext("name") == combo)
        assert w.findtext("confirm") == "false", combo
    # the outage button is the big red one (review issue 19), the alarm
    # vermillion since the colour-blind-safe palette (2026-12-21)
    out = buttons["OUTAGE"][0]
    assert int(out.findtext("width")) >= 400 and int(out.findtext("height")) >= 60
    c = out.find("background_color/color")
    assert (c.get("red"), c.get("green"), c.get("blue")) == ("213", "94", "0")


def test_panopticon_card_is_live_and_links_the_magnet_tab():
    text = PANOPTICON.read_text(encoding="utf-8")
    for pv in ("MAGNET_CURRENT", "FIELD", "NMR_D", "HEATER"):
        assert f"ca://UNH:GEN:MAG:{pv}<" in text, pv
    assert "<file>genesis_magnet.bob</file>" in text
    for f in ET.parse(BOB).getroot().iter("file"):
        assert (BOB.parent / f.text).exists(), f.text
    assert phoebus.LIVE_SCREENS["magnet"] == "genesis_magnet.bob"


def test_three_linked_targets_and_the_fringe_chart():
    # Elena Long (2026-11-06): current, field and NMR frequency on one row; the
    # fringe field against the magnet field in place of the supply-current trend
    root = ET.parse(BOB).getroot()
    widgets = {w.findtext("name"): w for w in root.iter("widget")}
    row = [widgets[n] for n in ("TargetCurrent", "TargetField", "TargetNMR")]
    assert len({w.findtext("y") for w in row}) == 1
    assert row[2].findtext("pv_name") == "ca://UNH:GEN:MAG:TARGET_NMR"
    assert widgets["TargetNucleus"].findtext("pv_name") == "ca://UNH:GEN:MAG:TARGET_NUCLEUS"
    assert "Trend_SupplyCurrent" not in widgets
    plot = widgets["FringeCalibrationPlot"]
    assert plot.findtext("x_axis/title") == "Magnet field (T)"
    assert plot.findtext("y_axes/y_axis/title") == "Fringe field (G)"
    xs = [t.findtext("x_pv") for t in plot.iter("trace")]
    ys = [t.findtext("y_pv") for t in plot.iter("trace")]
    # Elena Long (2026-12-09): the saved points blue, then the fit, then the
    # live reading (the field and fringe a saved point takes) as a red point
    # the same size, last so it is drawn over both
    assert xs == ["ca://UNH:GEN:MAG:CAL_FIELD", "ca://UNH:GEN:MAG:CAL_LINE_FIELD",
                  "=arrayOf(`ca://UNH:GEN:MAG:FIELD`)"]
    assert ys == ["ca://UNH:GEN:MAG:CAL_FRINGE", "ca://UNH:GEN:MAG:CAL_LINE_FRINGE",
                  "=arrayOf(`ca://UNH:GEN:MAG:FRINGE_FIELD_G`)"]
    colours = [tuple(int(t.find("color/color").get(c)) for c in ("red", "green", "blue"))
               for t in plot.iter("trace")]
    points, fit, now = colours
    # Okabe-Ito (2026-12-21): the points blue, the fit black, the live reading
    # vermillion (an orange fit and a vermillion point look alike to a
    # red/green colour-blind eye)
    assert points == (0, 114, 178)                               # blue
    assert fit == (0, 0, 0)                                      # black
    assert now == (213, 94, 0)                                   # vermillion
    sizes = [int(t.findtext("point_size")) for t in plot.iter("trace")]
    assert sizes[2] == sizes[0]                                  # colour only, not size
    assert plot.findtext("show_legend") == "false"               # no new label
    assert widgets["CalEquation"].findtext("pv_name") == "ca://UNH:GEN:MAG:CAL_EQUATION"


def test_to_zero_sits_right_of_hold_and_expert_shows_in_amber():
    # Ells (2026-12-14): a dedicated TO ZERO, to the right of HOLD
    root = ET.parse(BOB).getroot()
    named = {w.findtext("name"): w for w in root.iter("widget")}
    ramp, hold, zero = (named[n] for n in ("RampButton", "HoldButton", "ToZeroButton"))
    ys = {int(w.findtext("y")) for w in (ramp, hold, zero)}
    xs = [int(w.findtext("x")) for w in (ramp, hold, zero)]
    assert len(ys) == 1 and xs == sorted(xs)
    for a, b in ((ramp, hold), (hold, zero)):
        assert int(a.findtext("x")) + int(a.findtext("width")) < int(b.findtext("x"))
    assert zero.findtext("text") == "TO ZERO (0 A)"
    expert = named["ExpertBypass"]
    assert expert.findtext("visible") == "false"
    rule = expert.find("rules/rule")
    assert rule.get("prop_id") == "visible" and rule.findtext("pv_name") == "ca://UNH:GEN:MAG:EXPERT"
    text = BOB.read_text(encoding="utf-8")
    assert "LHe floor: 20 in (Expert: 16 in)" not in text
    assert "Ramps away from 0 A allowed" in text
