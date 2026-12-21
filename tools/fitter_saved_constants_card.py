#!/usr/bin/env python3
"""The NMR fitter screen's "Saved calibrations" card: Load an earlier one.

Run:  python tools/fitter_saved_constants_card.py   (idempotent)

Ells (2026-12-21): getting back an earlier calibration took copying its file
under a newer name and restarting the fitter.  The fitter now lists the newest
saved calibrations for its material (UNH:GEN:SSRF:FIT:CONSTANTS_ROW0-9: fit
time, P, r, CC, scale, phase; the one in use marked) and loads the one whose
row is written to LOAD_CONSTANTS_CMD, at once and with no restart
(online_fitter/epics_run.py).  This adds the card listing them, a Load button
on each row, below the screen's other cards; gui/genesis_ssrf_fitter.bob is
hand-made, so the card goes in by this script (as the insert picture does,
tools/insert_picture_screens.py).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREEN = ROOT / "gui" / "genesis_ssrf_fitter.bob"
ROWS = 10
CARD_X, CARD_Y, CARD_W = 20, 1570, 1220
ROW_H = 28
CARD_H = 50 + ROWS * ROW_H + 40
NAVY, NAVY_DARK, CARD_BG, MUTED = (0, 53, 145), (0, 29, 82), (240, 241, 244), (75, 85, 95)
PREFIX = "Saved_Constants"
_OURS = re.compile(rf'\s*<widget type="[^"]+" version="[^"]+">\s*<name>{PREFIX}[^<]*</name>.*?</widget>', re.S)


def _col(rgb):
    r, g, b = rgb
    return f'<color red="{r}" green="{g}" blue="{b}"/>'


def _rect(name, x, y, w, h, bg, line=None):
    border = (f"<line_width>2</line_width><line_color>{_col(line)}</line_color>" if line
              else "<line_width>0</line_width>")
    return (f'<widget type="rectangle" version="2.0.0"><name>{name}</name><x>{x}</x><y>{y}</y>'
            f"<width>{w}</width><height>{h}</height>{border}<background_color>{_col(bg)}</background_color></widget>")


def _label(name, text, x, y, w, h, size, bold, fg, wrap=False):
    style = "BOLD" if bold else "REGULAR"
    return (f'<widget type="label" version="2.0.0"><name>{name}</name><x>{x}</x><y>{y}</y>'
            f"<width>{w}</width><height>{h}</height><text>{text}</text>"
            f'<font><font family="Liberation Sans" style="{style}" size="{size}.0"/></font>'
            f"<foreground_color>{_col(fg)}</foreground_color><transparent>true</transparent>"
            f"<wrap_words>{str(wrap).lower()}</wrap_words></widget>")


def card() -> list[str]:
    x, y, w = CARD_X, CARD_Y, CARD_W
    out = [_rect(f"{PREFIX}_Card", x, y, w, CARD_H, CARD_BG, NAVY),
           _rect(f"{PREFIX}_Header", x, y, w, 38, NAVY_DARK),
           _label(f"{PREFIX}_Title", "Saved calibrations (newest first)", x + 15, y + 7, 430, 24, 14, True,
                  (255, 255, 255)),
           _label(f"{PREFIX}_Note", "Load puts that calibration in use at once, as if just fitted; Update "
                  "Constants saves a new one.  A restart keeps whichever is newer: the last Load or the "
                  "last Update Constants.", x + 450, y + 4, w - 465, 32, 9, False, (255, 255, 255), wrap=True)]
    for i in range(ROWS):
        ry = y + 48 + i * ROW_H
        out.append(f'<widget type="textupdate" version="2.0.0"><name>{PREFIX}_Row{i}</name>'
                   f"<x>{x + 20}</x><y>{ry}</y><width>{w - 140}</width><height>{ROW_H - 4}</height>"
                   f"<pv_name>ca://$(P):CONSTANTS_ROW{i}</pv_name>"
                   f'<font><font family="Liberation Mono" style="REGULAR" size="10.0"/></font>'
                   f"<tooltip>A saved calibration: when it was fitted, P, r, CC, scale, phase</tooltip>"
                   f"</widget>")
        out.append(f'<widget type="action_button" version="3.0.0"><name>{PREFIX}_Load{i}</name>'
                   f"<x>{x + w - 110}</x><y>{ry}</y><width>90</width><height>{ROW_H - 4}</height>"
                   f'<actions><action type="write_pv"><pv_name>ca://$(P):LOAD_CONSTANTS_CMD</pv_name>'
                   f"<value>{i}</value><description>Load</description></action></actions>"
                   f"<text>Load</text><tooltip>Use this saved calibration now (no restart)</tooltip></widget>")
    out.append(_label(f"{PREFIX}_Files", "Files: archive/events/ssrf/fitter_constants under the Genesis "
                      "data folder; never changed or deleted.", x + 20, y + 52 + ROWS * ROW_H, w - 40, 20, 9,
                      False, MUTED))
    return out


def apply(path: Path = SCREEN) -> bool:
    text = path.read_text(encoding="utf-8")
    block = "\n  " + "\n  ".join(card())
    first = _OURS.search(text)
    if first:                                       # in place, so other scripts' blocks stay put
        new = text[:first.start()] + "\x00" + _OURS.sub("", text[first.start():])
        new = new.replace("\x00", block, 1)
    else:
        new = text.replace("</display>", block.lstrip("\n") + "\n</display>", 1)
    height = CARD_Y + CARD_H + 20
    new = re.sub(r"(<display[^>]*>.*?<height>)\d+(</height>)", lambda m: f"{m.group(1)}{height}{m.group(2)}",
                 new, count=1, flags=re.S)
    if new != text:
        path.write_text(new, encoding="utf-8", newline="\n")
    return new != text


if __name__ == "__main__":
    print(f"{'updated' if apply() else 'already current'}: {SCREEN.relative_to(ROOT)}")
