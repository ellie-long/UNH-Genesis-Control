"""Genesis Cryogenics Fridge landscape GUI contract."""

from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
GUI = (
    ROOT
    / "gui/genesis_cryo_fridge.bob"
)


def load():
    root = ET.parse(GUI).getroot()
    widgets = root.findall("widget")
    by_name = {
        w.findtext("name"): w
        for w in widgets
    }
    return root, widgets, by_name


def rect(w):
    return tuple(
        int(w.findtext(key))
        for key in ("x", "y", "width", "height")
    )


DETAILS = ROOT / "gui/genesis_cryo_fridge_details.bob"


def test_fridge_landscape_canvas_and_inventory():
    """The insert picture in place of the lists (Ells, 2026-12-21), which
    moved to their own screen; still 1600 x 900, inside the canvas."""
    root, widgets, by_name = load()

    assert (
        int(root.findtext("width")),
        int(root.findtext("height"))
    ) == (1600, 900)

    assert len(widgets) == len(by_name) == 28

    assert Counter(w.get("type") for w in widgets) == {
        "label": 13,
        "textupdate": 8,
        "xyplot": 1,
        "rectangle": 3,
        "action_button": 2,
        "embedded": 1,
    }

    for name, w in by_name.items():
        x, y, width, height = rect(w)

        assert x >= 0 and y >= 0, name
        assert width > 0 and height > 0, name
        assert x + width <= 1600, name
        assert y + height <= 900, name


def test_fridge_picture_and_the_moved_lists():
    _, _, widgets = load()
    picture = widgets["Insert_Picture"]
    assert picture.get("type") == "embedded"
    assert picture.findtext("file") == "genesis_insert_picture.bob"
    assert picture.findtext("transparent") == "true"
    # the lists' button opens their screen
    button = widgets["Fridge_Details"]
    assert button.find(".//action[@type='open_display']/file").text == DETAILS.name
    assert not any("FRIDGE:F" in n for n in widgets)


def test_fridge_temperature_columns_and_history():
    """The lists, unchanged but for their y, on the details screen."""
    _, _, widgets = load()
    details = {w.findtext("name"): w for w in ET.parse(DETAILS).getroot().findall("widget")}

    for channel in range(1, 12):
        col = 0 if channel <= 6 else 1
        row = channel - 1 if channel <= 6 else channel - 7

        for offset, suffix in enumerate(
            ("TI", "RI", "Status", "Conn")
        ):
            y = 84 + 84 * row + 21 * offset

            for prefix, x in (
                ("L", 10 if col == 0 else 440),
                ("T", 160 if col == 0 else 590),
            ):
                name = (
                    f"{prefix}_UNH:GEN:CRYO:FRIDGE:"
                    f"F{channel}_{suffix}"
                )
                w = details[name]

                assert rect(w)[0] == x
                assert rect(w)[1] == y
                assert rect(w)[3] == 20

                if prefix == "T":
                    expected_pv = (
                        "ca://UNH:GEN:CRYO:FRIDGE:COMM"
                        if suffix == "Conn" else
                        f"ca://UNH:GEN:CRYO:FRIDGE:F{channel}_{suffix}"
                    )
                    assert w.findtext("pv_name") == expected_pv

    # the trend-history arrays, not a Data Browser, which started empty on
    # every open (tools/cryo_history_trends.py; an operator's request,
    # 2026-12-08)
    plot = widgets["Trend_Fridge"]

    assert plot.get("type") == "xyplot"
    assert rect(plot) == (330, 144, 1260, 606)
    # the thermometers, then the vapour-pressure temperature, drawn last so it
    # shows over them (Elena Long, 2026-12-10), in its own violet (2026-12-21)
    assert [t.findtext("y_pv") for t in plot.iter("trace")] == [
        f"ca://UNH:GEN:HIST:FRIDGE:F{i}_TI" for i in range(1, 12)
    ] + ["ca://UNH:GEN:HIST:FRIDGE:VapT"]
    last = list(plot.iter("trace"))[-1].find("color/color")
    assert (last.get("red"), last.get("green"), last.get("blue")) == ("150", "0", "255")
    assert "vapor" in plot.findtext("title")
    assert {t.findtext("x_pv") for t in plot.iter("trace")} == {
        "ca://UNH:GEN:HIST:FRIDGE:TIME"
    }
    assert plot.findtext("show_toolbar") == "true"
