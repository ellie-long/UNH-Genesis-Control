"""Nothing on the Microwave screen is drawn on top of anything else.

Ells (2026-12-08) found the robot card's Joystick / Stop / HW-limit row drawn
over its Robot fault row and Open Robot Details button, and the RF state rows
drawn over the RF safety note.  Both rows were added later at the y of an
existing row.  This keeps that from coming back.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

SCREEN = Path(__file__).resolve().parents[1] / "gui" / "genesis_microwave.bob"

#: cards draw a title label across their whole header band; status widgets in
#: that band (right of the short, left-aligned title) are deliberate
TITLE_BAND = {"Supervisor_Card_Title": {"MW_Limits_L", "MW_Limits_V", "MW_Expert_Status"}}


def boxes():
    root = ET.parse(SCREEN).getroot()
    out = []
    for w in root.findall("widget"):
        if w.get("type") in ("rectangle", "group"):
            continue
        x, y = int(float(w.findtext("x") or 0)), int(float(w.findtext("y") or 0))
        width, height = int(float(w.findtext("width") or 0)), int(float(w.findtext("height") or 0))
        out.append((w.findtext("name"), x, y, x + width, y + height))
    return root, out


def test_no_widgets_overlap():
    _, items = boxes()
    overlaps = []
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]:
                if b[0] in TITLE_BAND.get(a[0], ()) or a[0] in TITLE_BAND.get(b[0], ()):
                    continue
                overlaps.append((a[0], b[0]))
    assert not overlaps


def test_everything_fits_on_the_screen():
    root, items = boxes()
    width, height = int(root.findtext("width")), int(root.findtext("height"))
    assert max(b[3] for b in items) <= width
    assert max(b[4] for b in items) <= height
