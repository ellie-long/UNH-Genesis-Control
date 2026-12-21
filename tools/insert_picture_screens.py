#!/usr/bin/env python3
"""Put the Panopticon's insert picture on the hand-made screens.

Run:  python tools/insert_picture_screens.py
(again after make_panopticon.py changes the picture's size; it is idempotent).

Ells (2026-12-21): the insert drawing, with each thermometer's box in its trace
colour, beside the Microwave and NMR fitter screens' contents, so a reading can
be matched to where the sensor sits.  Those two screens are not generated, so
this adds (or replaces) one embedded widget, Insert_Picture
(make_panopticon.insert_embed), in a column on the right, and widens the
display and its header bar to make room.  Each stays within 1600 px, the cryo
Fridge screen's width, which fits the DAQ's monitor at Phoebus's 125 % default
zoom.  The generated screens put
it in themselves (make_panopticon's large views, make_magnet_screen.py,
cryo_history_trends.py for the cryo Fridge screen).
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_panopticon", ROOT / "tools" / "make_panopticon.py")
panopticon = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(panopticon)

#: screen -> (old width, picture x, picture top, picture width, header widget)
SCREENS = {
    "genesis_microwave.bob": (1180, 1190, 120, 290, "Header_Background"),
    "genesis_ssrf_fitter.bob": (1260, 1268, 120, 262, "Header_Background"),
}
_EMBED = re.compile(r'\s*<widget type="embedded" version="[^"]+">\s*<name>Insert_Picture</name>.*?</widget>', re.S)


def apply(name: str) -> bool:
    path = ROOT / "gui" / name
    old_w, x, y, w, header = SCREENS[name]
    text = path.read_text(encoding="utf-8")
    embed = "\n  " + panopticon.insert_embed(x, y, w)
    if _EMBED.search(text):                         # in place, so other scripts' blocks stay put
        new = _EMBED.sub(lambda _m: embed, text, count=1)
    else:
        new = text.replace("</display>", embed.lstrip("\n") + "\n</display>", 1)
    width = x + w + 8
    new = re.sub(r"(<display[^>]*>.*?<width>)\d+(</width>)", lambda m: f"{m.group(1)}{width}{m.group(2)}",
                 new, count=1, flags=re.S)
    new = re.sub(rf"(<name>{header}</name>.*?<width>)\d+(</width>)", lambda m: f"{m.group(1)}{width}{m.group(2)}",
                 new, count=1, flags=re.S)
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
    return new != text


if __name__ == "__main__":
    for screen in SCREENS:
        print(f"{'updated' if apply(screen) else 'already current'}: gui/{screen}")
