#!/usr/bin/env python3
"""Colour-blind-safe trace colours for the Data Browser trends (gui/*.plt).

Run:  python tools/trend_colours.py
(rewrites the trace colours of every gui/*.plt in place; running it again
changes nothing.  tools/make_cryo_screens.py runs recolour() on the trends it
ports from Farooq's DAQ screens, so a regeneration keeps these colours.)

A shift worker is red/green colour-blind (Elena Long, 2026-12-21).  The Data
Browser trends came with blue, red, green, purple, orange and teal traces, red
and green often in the same plot.  Now:

* a thermometer (F1-F11, T1, T3, M1-M5) has the colour it has on every
  Genesis screen: tools/make_panopticon.py's FRIDGE_T (blues, lighter higher in
  the fridge) and MAGNET_T (oranges to browns, M1 lightest);
* every other trace takes the next of Okabe & Ito's colour-blind-safe set, in
  the order of SEQUENCE: blue, orange, black, reddish purple, sky blue,
  vermillion, bluish green (no yellow: too pale as a line on white).

Only the numbers inside each trace's <color> change; the file is otherwise
left as it is.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI = ROOT / "gui"

_spec = importlib.util.spec_from_file_location("make_panopticon", Path(__file__).with_name("make_panopticon.py"))
pan = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pan)

#: the colours of a trend's non-thermometer traces, in order
SEQUENCE = tuple(pan.OKABE_ITO[k] for k in ("blue", "orange", "black", "reddish purple", "sky blue",
                                            "vermillion", "bluish green"))
#: every thermometer's colour, as on the Panopticon
THERMOMETERS = {**pan.FRIDGE_T, **pan.MAGNET_T}

_PV = re.compile(r"<pv>.*?</pv>", re.S)
_NAME = re.compile(r"<name>([^<]*)</name>")
_COLOR = re.compile(r"(<color>\s*<red>)\d+(</red>\s*<green>)\d+(</green>\s*<blue>)\d+(</blue>\s*</color>)")
_SENSOR = re.compile(r":((?:F|M)\d+|T[13])_TI$")


def trace_colour(pv_name: str, index: int) -> tuple[int, int, int]:
    """The colour of a trace: its thermometer's, or the index-th of SEQUENCE."""
    m = _SENSOR.search(pv_name.strip())
    if m and m.group(1) in THERMOMETERS:
        return THERMOMETERS[m.group(1)]
    return SEQUENCE[index % len(SEQUENCE)]


def recolour(text: str) -> str:
    """A .plt's text with every trace in its colour-blind-safe colour."""
    index = 0

    def one(m):
        nonlocal index
        block = m.group(0)
        name = _NAME.search(block)
        sensor = bool(name and _SENSOR.search(name.group(1).strip()))
        rgb = trace_colour(name.group(1) if name else "", index)
        if not sensor:
            index += 1
        r, g, b = rgb
        return _COLOR.sub(lambda c: f"{c.group(1)}{r}{c.group(2)}{g}{c.group(3)}{b}{c.group(4)}", block, count=1)

    return _PV.sub(one, text)


def apply(paths=None) -> list[Path]:
    """Recolour the trends in place; returns the files that changed."""
    changed = []
    for path in paths or sorted(GUI.glob("*.plt")):
        text = path.read_text(encoding="utf-8")
        new = recolour(text)
        if new != text:
            path.write_text(new, encoding="utf-8", newline="\n")
            changed.append(path)
    return changed


if __name__ == "__main__":
    for p in apply():
        print(f"recoloured: {p}")
