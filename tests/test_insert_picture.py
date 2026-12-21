"""The Panopticon's insert picture on other screens, 125 % zoom, and the
pressure plot's autoscale (Ells, 2026-12-21).

The insert drawing, with each thermometer's box in its trace colour, is built
once (tools/make_panopticon.py: build_insert -> gui/genesis_insert_picture.bob)
and embedded beside the plots and readings of the screens where it helps match
a colour to a place: the cryo Fridge screen (in place of its lists, which moved
to their own screen), the Panopticon's Pressures, Flows, Magnet level and
Magnet thermometry views, the Magnet screen, the Microwave screen and the NMR
fitter.  Every display opens at 125 %, so each screen stays within the 1600 px of the
cryo Fridge screen, which fits the DAQ's monitor at 125 %, but for the Magnet
screen, which scrolls a little.
"""

from __future__ import annotations

import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUI = ROOT / "gui"
PICTURE = GUI / "genesis_insert_picture.bob"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pan = _load("make_panopticon", ROOT / "tools" / "make_panopticon.py")
screens_tool = _load("insert_picture_screens", ROOT / "tools" / "insert_picture_screens.py")

#: screen -> does it fit within MAX_WIDTH at 125 %
WITH_PICTURE = {
    "genesis_cryo_fridge.bob": True,
    "genesis_panopticon_pressures.bob": True,
    "genesis_panopticon_flows.bob": True,
    "genesis_panopticon_magnet_level.bob": True,
    "genesis_panopticon_magnet_thermometry.bob": True,
    "genesis_microwave.bob": True,
    "genesis_ssrf_fitter.bob": True,
    "genesis_magnet.bob": False,
}
#: the widest screen known to fit the DAQ's monitor at 125 % (Ells, 2026-12-21):
#: the cryo Fridge screen, 1600 px as it always was
MAX_WIDTH = 1600


def _box(w):
    return tuple(int(w.findtext(k)) for k in ("x", "y", "width", "height"))


def test_the_picture_is_the_panopticons_drawing():
    """Generated, up to date, every widget on the canvas (a group at a negative
    position, the first try, is not drawn inside an embedded display)."""
    assert PICTURE.read_text(encoding="utf-8") == pan.build_insert()
    root = ET.parse(PICTURE).getroot()
    width, height = int(root.findtext("width")), int(root.findtext("height"))
    widgets = root.findall("widget")
    assert not any(w.get("type") == "group" for w in widgets)
    for w in widgets:
        x, y, ww, hh = _box(w)
        assert x >= 0 and y >= 0 and x + ww <= width + 1, w.findtext("name")
    names = {w.findtext("name") for w in widgets}
    sensors = {*pan.FRIDGE_T, *pan.MAGNET_T}
    assert {f"Insert_{s}" for s in sensors} <= names               # every readout box
    assert {f"Marker_{s}" for s in sensors} <= names
    # the drawing starts below the empty strip the embeds lay over
    assert min(_box(w)[1] for w in widgets if w.findtext("name") != "Page") >= pan.INSERT_TOP
    assert "panopticon" not in PICTURE.name                        # the cryo screens embed it


@pytest.mark.parametrize("screen", sorted(WITH_PICTURE))
def test_screens_embed_the_picture_within_their_canvas(screen):
    root = ET.parse(GUI / screen).getroot()
    width, height = int(root.findtext("width")), int(root.findtext("height"))
    embeds = [w for w in root.iter("widget") if w.get("type") == "embedded"
              and w.findtext("file") == PICTURE.name]
    assert len(embeds) == 1, screen
    e = embeds[0]
    x, y, w, h = _box(e)
    assert x >= 0 and y >= 0 and x + w <= width and y + h <= height, (screen, x, y, w, h)
    assert e.findtext("resize") == "1" and e.findtext("transparent") == "true"
    # nothing else under the drawing (the embed's empty top strip may cover a header)
    top = y + round(pan.INSERT_TOP * w / 383)
    for other in root.findall("widget"):
        if other is e or other.get("type") == "rectangle" or other.findtext("name") in ("Page",):
            continue
        ox, oy, ow, oh = _box(other)
        overlaps = ox < x + w and x < ox + ow and oy < y + h and top < oy + oh
        assert not overlaps, (screen, other.findtext("name"))
    assert (width <= MAX_WIDTH) == WITH_PICTURE[screen], (screen, width)


def test_hand_made_screens_are_current():
    """tools/insert_picture_screens.py has nothing left to do."""
    for name in screens_tool.SCREENS:
        text = (GUI / name).read_text(encoding="utf-8")
        assert screens_tool.apply(name) is False, name
        assert (GUI / name).read_text(encoding="utf-8") == text


def test_every_phoebus_settings_file_opens_at_125_percent():
    for ini in sorted((ROOT / "configs" / "phoebus").glob("*.ini")):
        assert "org.csstudio.display.builder.runtime/default_zoom_factor=125" in \
            ini.read_text(encoding="utf-8").splitlines(), ini.name
    sim = (ROOT / "cooldown_sim" / "phoebus.py").read_text(encoding="utf-8")
    assert "org.csstudio.display.builder.runtime/default_zoom_factor=125" in sim


def test_fridge_pressure_plots_autoscale():
    """Autoscaled by default; safe on the log axis because the trend history
    publishes readings <= 0 as gaps (positive_only)."""
    for screen, name in (("genesis_panopticon.bob", "Trend_FridgePressures"),
                         ("genesis_panopticon_pressures.bob", "Trend_FridgePressuresLarge")):
        root = ET.parse(GUI / screen).getroot()
        plot = next(w for w in root.iter("widget") if w.findtext("name") == name)
        axis = plot.find("y_axes/y_axis")
        assert axis.findtext("log_scale") == "true" and axis.findtext("autoscale") == "true", screen
    settings = (ROOT / "configs" / "target_physical" / "trend_history" / "settings.yaml").read_text(encoding="utf-8")
    press = settings[settings.index("    PRESS:"):settings.index("    LEVEL:")]
    assert re.search(r"positive_only:\s*true", press)
