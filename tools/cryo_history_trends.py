#!/usr/bin/env python3
"""Give the Cryo Fridge screen a trend that is full the moment it opens.

Run:  python tools/cryo_history_trends.py
(tools/make_cryo_screens.py also runs it after regenerating the screens.)

The Fridge screen (gui/genesis_cryo_fridge.bob) is imported from Farooq's
DAQ screens, with an embedded Data Browser (genesis_cryo_fridge.plt) of the
fridge thermometers.  A Data Browser plots only what arrives while it is
open: Phoebus back-fills one only from an archive server it knows, and the
Genesis CSV archive is not one, so the trend started empty on every open.
This replaces it, at the same place and size, with an XY plot of the
trend-history IOC's arrays (UNH:GEN:HIST:FRIDGE, 6 h, back-filled from the
CSV archive at start-up), drawn like the Panopticon's fridge thermometry:
the same colours and the same 0.5-10 K range once the fridge is cold.
An operator's request, 2026-12-08 (Elena Long).
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRIDGE_BOB = ROOT / "gui" / "genesis_cryo_fridge.bob"

_spec = importlib.util.spec_from_file_location("make_panopticon", ROOT / "tools" / "make_panopticon.py")
panopticon = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(panopticon)

#: the thermometers the Data Browser plotted (genesis_cryo_fridge.plt)
FRIDGE_SENSORS = tuple(f"F{i}" for i in range(1, 12))
#: where the Data Browser was
FRIDGE_TREND_BOX = (880, 114, 710, 600)
#: minutes shown on opening; zoom out with the toolbar to the history's 6 h
FRIDGE_TREND_SPAN = 60

_OLD = re.compile(r'  <widget type="(?:databrowser|xyplot)" version="[^"]+">\s*<name>(?:Trend|Trend_Fridge)</name>'
                  r".*?</widget>", re.S)


def fridge_trend() -> str:
    x, y, w, h = FRIDGE_TREND_BOX
    return "  " + panopticon.history_plot(
        "Fridge", "Fridge thermometry (K); black: vapor-pressure T", x, y, w, h, "FRIDGE",
        [(s, f"{s}_TI", panopticon.FRIDGE_T[s], 0) for s in FRIDGE_SENSORS] + [panopticon.VAPOR_TRACE],
        [("K", False, 0, 300)], FRIDGE_TREND_SPAN, script=panopticon.fridge_range_script(),
        legend=True)


def apply(path: Path = FRIDGE_BOB) -> bool:
    """Put the history trend in place of the screen's trend; True if it changed."""
    text = path.read_text(encoding="utf-8")
    found = _OLD.findall(text)
    if len(found) != 1:
        raise RuntimeError(f"{path.name}: expected one Trend widget, found {len(found)}")
    new = _OLD.sub(lambda _m: fridge_trend(), text)
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
    return new != text


if __name__ == "__main__":
    print(f"{'updated' if apply() else 'already current'}: {FRIDGE_BOB}")
