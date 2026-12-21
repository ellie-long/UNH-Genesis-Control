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
FRIDGE_TREND_BOX = (330, 144, 1260, 606)
#: minutes shown on opening; zoom out with the toolbar to the history's 6 h
FRIDGE_TREND_SPAN = 60

_OLD = re.compile(r'  <widget type="(?:databrowser|xyplot)" version="[^"]+">\s*<name>(?:Trend|Trend_Fridge)</name>'
                  r".*?</widget>", re.S)


def fridge_trend() -> str:
    x, y, w, h = FRIDGE_TREND_BOX
    return "  " + panopticon.history_plot(
        "Fridge", "Fridge thermometry (K); violet: vapor-pressure T", x, y, w, h, "FRIDGE",
        [(s, f"{s}_TI", panopticon.FRIDGE_T[s], 0) for s in FRIDGE_SENSORS] + [panopticon.VAPOR_TRACE],
        [("K", False, 0, 300)], FRIDGE_TREND_SPAN, script=panopticon.fridge_range_script(),
        legend=True)


#: The Panopticon's insert picture (gui/genesis_insert_picture.bob) in place
#: of the lists of thermometer readings, so each trace's colour can be matched
#: to where the sensor sits (Ells, 2026-12-21).  The lists (temperature,
#: resistance, status and connection of F1-F11) are shown on no other screen, so
#: they move, unchanged, to their own screen (DETAILS_BOB), opened by a button.
#: The screen stays 1600 px wide: at Phoebus's 125 % default zoom that fits a
#: 1920 px monitor.
PICTURE_BOX = (10, 140, 300, 610)
SCREEN_WIDTH = 1600
DETAILS_BOB = ROOT / "gui" / "genesis_cryo_fridge_details.bob"
DETAILS_BUTTON = (330, 112, 260, 26)
_PICTURE = re.compile(r'  <widget type="embedded" version="[^"]+">\s*<name>Insert_Picture</name>.*?</widget>\n?', re.S)
_DETAILS_BUTTON = re.compile(r'  <widget type="action_button" version="[^"]+">\s*<name>Fridge_Details</name>.*?</widget>\n?', re.S)
#: one widget of the lists: label L_... or reading T_... of F<n>_TI / _RI / _Status / _Conn
_LIST_WIDGET = re.compile(r'  <widget type="(?:label|textupdate)" version="[^"]+">\s*<name>[LT]_UNH:GEN:CRYO:FRIDGE:'
                          r'F\d+_(?:TI|RI|Status|Conn)</name>.*?</widget>\n?', re.S)
#: the lists start at y = 145 on the Fridge screen; on their own screen, under its title
LIST_TOP, DETAILS_TOP = 145, 84


def details_screen(widgets) -> str:
    """The moved lists on a screen of their own, shifted up under a title."""
    shifted = [re.sub(r"<y>(\d+)</y>", lambda m: f"<y>{int(m.group(1)) - LIST_TOP + DETAILS_TOP}</y>", w, count=1)
               for w in widgets]
    height = max(int(v) for w in shifted for v in re.findall(r"<y>(\d+)</y>", w)) + 40
    # the cryo screens' own header bar and title (tests/test_cryo_gui_static.py)
    title = ('  <widget type="rectangle" version="2.0.0">\n    <name>UNH_Header</name>\n    <x>0</x>\n'
             '    <y>0</y>\n    <width>870</width>\n    <height>64</height>\n    <line_width>0</line_width>\n'
             '    <background_color>\n      <color red="0" green="36" blue="92" alpha="255" />\n'
             '    </background_color>\n  </widget>\n'
             '  <widget type="label" version="2.0.0">\n    <name>UNH_Header_Title</name>\n    <x>18</x>\n'
             '    <y>15</y>\n    <width>834</width>\n    <height>32</height>\n'
             '    <text>UNH Genesis - Fridge sensor details</text>\n    <transparent>true</transparent>\n'
             '    <font>\n      <font family="Liberation Sans" style="BOLD" size="20.0" />\n    </font>\n'
             '    <foreground_color>\n      <color red="255" green="255" blue="255" alpha="255" />\n'
             '    </foreground_color>\n  </widget>\n'
             '  <widget type="label" version="2.0.0">\n    <name>Details_Title</name>\n    <x>10</x>\n'
             '    <y>70</y>\n    <width>840</width>\n    <height>10</height>\n'
             '    <text>F1-F11: temperature, resistance, status, connection</text>\n'
             '    <font>\n      <font family="Liberation Sans" style="REGULAR" size="9.0" />\n    </font>\n  </widget>\n')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            "<!-- Generated by tools/cryo_history_trends.py: the lists moved off the Fridge screen. -->\n"
            '<display version="2.0.0">\n  <name>Genesis Cryo - Fridge sensor details</name>\n'
            f"  <width>870</width>\n  <height>{height}</height>\n" + title + "".join(shifted) + "</display>\n")


def details_button() -> str:
    x, y, w, h = DETAILS_BUTTON
    return (f'  <widget type="action_button" version="3.0.0">\n    <name>Fridge_Details</name>\n'
            f"    <x>{x}</x>\n    <y>{y}</y>\n    <width>{w}</width>\n    <height>{h}</height>\n"
            f'    <actions>\n      <action type="open_display">\n        <file>{DETAILS_BOB.name}</file>\n'
            f"        <target>tab</target>\n        <description>Resistances, status, connection</description>\n"
            f"      </action>\n    </actions>\n    <text>Resistances, status, connection</text>\n"
            f"    <tooltip>Every fridge thermometer's temperature, resistance, status and connection</tooltip>\n"
            f"  </widget>\n")


def insert_picture() -> str:
    """The picture fills PICTURE_BOX's width, its drawing starting at the box's top
    (make_panopticon.insert_embed)."""
    x, y, w, _h = PICTURE_BOX
    return "  " + panopticon.insert_embed(x, y, w) + "\n"


def _widen(text: str) -> str:
    """The display, the header bar and the title span SCREEN_WIDTH."""
    text = re.sub(r"(<display[^>]*>\s*<name>[^<]*</name>\s*<width>)\d+(</width>)",
                  lambda m: f"{m.group(1)}{SCREEN_WIDTH}{m.group(2)}", text, count=1)
    for name, margin in (("UNH_Header", 0), ("UNH_Header_Title", 18), ("Title_ls224_fridge", 10)):
        text = re.sub(rf"(<name>{name}</name>.*?<width>)\d+(</width>)",
                      lambda m, mg=margin: f"{m.group(1)}{SCREEN_WIDTH - 2 * mg}{m.group(2)}",
                      text, count=1, flags=re.S)
    return text


def apply(path: Path = FRIDGE_BOB) -> bool:
    """Put the history trend in place of the screen's trend, the insert picture
    in place of the lists (moved to DETAILS_BOB) and a button to them; True if
    the screen changed."""
    text = path.read_text(encoding="utf-8")
    found = _OLD.findall(text)
    if len(found) != 1:
        raise RuntimeError(f"{path.name}: expected one Trend widget, found {len(found)}")
    new = _OLD.sub(lambda _m: fridge_trend(), text)
    moved = _LIST_WIDGET.findall(new)
    if moved:                                   # a freshly regenerated screen still has them
        DETAILS_BOB.write_text(details_screen(moved), encoding="utf-8", newline="\n")
        new = _LIST_WIDGET.sub("", new)
    elif not DETAILS_BOB.exists():
        raise RuntimeError(f"{path.name}: the lists are gone and {DETAILS_BOB.name} is missing")
    new = _PICTURE.sub("", new)
    new = _DETAILS_BUTTON.sub("", new)
    new = new.replace("</display>", insert_picture() + details_button() + "</display>", 1)
    new = _widen(new)
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
    return new != text


if __name__ == "__main__":
    print(f"{'updated' if apply() else 'already current'}: {FRIDGE_BOB}")
