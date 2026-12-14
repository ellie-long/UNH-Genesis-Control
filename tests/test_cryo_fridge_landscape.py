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


def test_fridge_landscape_canvas_and_inventory():
    root, widgets, by_name = load()

    assert (
        int(root.findtext("width")),
        int(root.findtext("height"))
    ) == (1600, 900)

    assert len(widgets) == len(by_name) == 114

    assert Counter(w.get("type") for w in widgets) == {
        "label": 57,
        "textupdate": 52,
        "xyplot": 1,
        "rectangle": 3,
        "action_button": 1,
    }

    for name, w in by_name.items():
        x, y, width, height = rect(w)

        assert x >= 0 and y >= 0, name
        assert width > 0 and height > 0, name
        assert x + width <= 1600, name
        assert y + height <= 900, name


def test_fridge_temperature_columns_and_history():
    _, _, widgets = load()

    for channel in range(1, 12):
        col = 0 if channel <= 6 else 1
        row = channel - 1 if channel <= 6 else channel - 7

        for offset, suffix in enumerate(
            ("TI", "RI", "Status", "Conn")
        ):
            y = 145 + 84 * row + 21 * offset

            for prefix, x in (
                ("L", 10 if col == 0 else 440),
                ("T", 160 if col == 0 else 590),
            ):
                name = (
                    f"{prefix}_UNH:GEN:CRYO:FRIDGE:"
                    f"F{channel}_{suffix}"
                )
                w = widgets[name]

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
    assert rect(plot) == (880, 114, 710, 600)
    # the thermometers, then the vapour-pressure temperature in black, drawn
    # last so it shows over them (Elena Long, 2026-12-10)
    assert [t.findtext("y_pv") for t in plot.iter("trace")] == [
        f"ca://UNH:GEN:HIST:FRIDGE:F{i}_TI" for i in range(1, 12)
    ] + ["ca://UNH:GEN:HIST:FRIDGE:VapT"]
    last = list(plot.iter("trace"))[-1].find("color/color")
    assert (last.get("red"), last.get("green"), last.get("blue")) == ("0", "0", "0")
    assert "vapor" in plot.findtext("title")
    assert {t.findtext("x_pv") for t in plot.iter("trace")} == {
        "ca://UNH:GEN:HIST:FRIDGE:TIME"
    }
    assert plot.findtext("show_toolbar") == "true"


def test_fridge_trend_is_the_generated_history_plot():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "cryo_history_trends", ROOT / "tools" / "cryo_history_trends.py"
    )
    trends = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trends)
    text = (ROOT / "gui" / "genesis_cryo_fridge.bob").read_text(encoding="utf-8")
    assert trends.fridge_trend().strip() in text, "run: python tools/cryo_history_trends.py"
    # the history holds every thermometer the trend shows
    import yaml
    hist = yaml.safe_load((ROOT / "configs/target_physical/trend_history/settings.yaml")
                          .read_text(encoding="utf-8"))["trend_history"]
    sources = hist["groups"]["FRIDGE"]["sources"]
    for s in trends.FRIDGE_SENSORS:
        assert sources[f"{s}_TI"] == f"UNH:GEN:CRYO:FRIDGE:{s}_TI"
    assert hist.get("backfill") is True and hist["window"] >= trends.FRIDGE_TREND_SPAN * 60


def test_fridge_status_lhe_and_navigation():
    root, _, widgets = load()

    assert rect(widgets["Genesis_Status_Card"]) == (
        8, 760, 760, 115
    )
    assert rect(widgets["Genesis_LHe_Card"]) == (
        800, 760, 790, 115
    )

    lhe = widgets["Genesis_LHe_Title"]
    assert "inch" in (
        lhe.findtext("text") or ""
    )

    expected = {
        "Genesis_LHe_Level_V":
            "ca://UNH:GEN:CRYO:FRIDGE:LHE:Fridge_LI",
        "Genesis_LHe_Status_V":
            "ca://UNH:GEN:CRYO:FRIDGE:LHE:Fridge_Status",
        "Genesis_LHe_Heartbeat_V":
            "ca://UNH:GEN:CRYO:FRIDGE:LHE:MAN:lhe_fridge_time",
    }

    for name, pv in expected.items():
        assert widgets[name].findtext("pv_name") == pv

    back = widgets["Genesis_Back"]
    actions = back.findall(
        ".//action[@type='open_display']"
    )

    assert len(actions) == 1
    assert actions[0].findtext("file") == (
        "genesis_cryo.bob"
    )

    assert not root.findall(
        ".//action[@type='write_pv']"
    )
