#!/usr/bin/env python3
"""Generate gui/genesis_panopticon.bob, the Genesis "Panopticon" overview.

Run:  python tools/make_panopticon.py

One wide, read-only screen modelled on the LabVIEW DAQ's overview: Magnet,
Fridge, Shells and Lab space trends on the left, the target insert drawn in
the centre with every thermometer's reading at its sensor's position, and
NMR, holeburning (ssRF), superconducting magnet, microwaves, EPR and slow
sweep on the right.

Only PVs that Genesis serves appear on the screen (checked by
tests/cooldown_sim/test_cooldown_sim_panopticon.py).  Instruments Genesis
does not read yet are drawn as grey placeholders labelled "not in Genesis
yet", with no PV, in the place the DAQ shows them, so they can be wired
later: each one is a widget named ``Placeholder_<key>``.

Like the main Cryo screen, the overview is read-only: no PV writes, only
links to the subsystem screens, where the controls are.  The exceptions
(Ells, 2026-12-16): the Flows view's heat baseline; the Slowsweep card's
controls, which drive the microwave supervisor's step-and-dwell sweep exactly
as the Microwave screen does (the supervisor checks every point against the
frequency window); and the Microwaves card's two setpoints: the output
frequency, the supervisor's OutputFrequency as on its Operator Supervisor
screen (the supervisor refuses a frequency outside its window), and the UCA
voltage, the same PV and connected-only rule as the Microwave and SPD1305X
screens (the UCA IOC caps it at its max_voltage).

Trend windows follow the DAQ screen (magnet thermometry 15 min, fridge
thermometry 40 min, pressures 1 h, polarization 3 h, shells vacuum 2 days).
The trends are XY plots of the trend-history IOC's arrays
(logic_devices/trend_history.py, prefix UNH:GEN:HIST), not strip charts: a
strip chart only plots what arrives while the screen is open (Phoebus can
back-fill one only from an archive data source it knows, and the Genesis CSV
archive is not one), so it started blank on every open or reload.  The
history IOC keeps 6 h (shells vacuum 2 days) and back-fills from the CSV
archive at start-up, so the plots are full the moment the screen opens; zoom
out (toolbar) to see more than the DAQ window.  The x axis is time relative
to now in minutes (hours for the shells vacuum), 0 = the newest sample; it is
wall time, so under the simulator at speed N a window spans N times as much
simulated time.

The Pressures and Flows buttons in the Fridge Space header, Level and
Thermometry in the Magnet Space header, and Pressure in the Shells Space
header open those plots full size in their own tabs (gui/genesis_panopticon_*.bob, also written by this script:
build_large, LARGE_VIEWS).

Pressures are all in Torr.  The TPG 262 reads in whatever unit its front
panel is set to (Pump_Unit: mbar, Torr or Pa); the trend-history IOC follows
that unit and converts, so the Roots gauges' read-backs here are its
PRESS:Pump_Torr_NOW / OVC_Torr_NOW, not the raw Pump_PI / OVC_PI.
"""

from __future__ import annotations

from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "gui" / "genesis_panopticon.bob"
#: One screen at 100% zoom: the display area of a maximized Phoebus window on
#: a 1920x1080 monitor (below the menu, toolbar, tab and zoom rows, above the
#: status bar) is about 1910 x 920.
W, H = 1900, 915
#: the large pressures view: fits a maximized Phoebus window on a 1920x1080
#: monitor, or its own window when the tab is dragged out
PRESSURES_LARGE = ROOT / "gui" / "genesis_panopticon_pressures.bob"
FLOWS_LARGE = ROOT / "gui" / "genesis_panopticon_flows.bob"
MAGNET_LEVEL_LARGE = ROOT / "gui" / "genesis_panopticon_magnet_level.bob"
MAGNET_THERMOMETRY_LARGE = ROOT / "gui" / "genesis_panopticon_magnet_thermometry.bob"
SHELLS_LARGE = ROOT / "gui" / "genesis_panopticon_shells_pressure.bob"
LARGE_W, LARGE_H = 1400, 820

CRYO = "UNH:GEN:CRYO"
HIST = "UNH:GEN:HIST"
FIT = "UNH:GEN:SSRF:FIT"
SSRF = "UNH:GEN:SSRF"
MW = "UNH:GEN:MW"
MAG = "UNH:GEN:MAG"

# Genesis palette (tools/make_cryo_screens.py)
NAVY = (0, 53, 145)
NAVY_DARK = (0, 36, 92)
CARD = (245, 248, 252)
CARD_HEADER = (220, 231, 243)
WHITE = (255, 255, 255)
TEXT = (28, 38, 48)
MUTED = (85, 96, 108)

# Colour-blind-safe colours (Elena Long, 2026-12-21).  A shift worker is
# red/green colour-blind, so no Genesis screen tells two things apart by red
# against green.  Status (LEDs, alarm lines, buttons), as Ells chose: OK / on
# a blue-leaning green, alarm vermillion, warning yellow, off / inactive grey;
# every status light keeps its text label.  The same four are the Phoebus
# named alarm colours (configs/phoebus/genesis_colors.def).  The off grey is
# lighter than Phoebus's: to a deuteranope the OK green looks a mid grey, and
# a light grey "off" stays clearly different from it.
STATUS_OK = (0, 158, 115)
ALARM = (213, 94, 0)
WARNING = (240, 190, 0)
OFF = (190, 190, 190)
#: Okabe & Ito's colour-blind-safe set, for every multi-trace plot that is not
#: thermometry.  Yellow only on dark backgrounds or as a fill: it is too pale
#: for a line on white.
OKABE_ITO = {"black": (0, 0, 0), "orange": (230, 159, 0), "sky blue": (86, 180, 233),
             "bluish green": (0, 158, 115), "yellow": (240, 228, 66), "blue": (0, 114, 178),
             "vermillion": (213, 94, 0), "reddish purple": (204, 121, 167)}
#: a reference line that is not a status: the magnet top on the level bar
#: and in the insert drawing (was amber, too close to the alarm line's
#: vermillion for a red/green colour-blind eye)
REFERENCE = (64, 70, 80)
# placeholders: instruments not read by Genesis yet
GREY_FILL = (230, 230, 230)
GREY_LINE = (165, 165, 165)
GREY_TEXT = (120, 120, 120)
# the insert drawing
DEWAR = (204, 226, 246)
STEEL = (64, 70, 80)
INSERT = (246, 248, 251)
BAFFLE = (240, 140, 30)
COIL = (250, 205, 40)
COIL_LINE = (170, 130, 0)

NOT_YET = "not in Genesis yet"

#: Trace colour of every thermometer: its readout box in the insert drawing
#: has the same colour.  T1 and T3 (target cup, served by the magnet LS224)
#: are drawn with the fridge, where they sit.
#:
#: Colour-blind-safe shading (Ells's scheme, Elena Long, 2026-12-21): the
#: fridge thermometers are split by where they sit into four colour families,
#: none of them the magnet's oranges to browns.  Thirteen shades of one blue were
#: too close to tell apart on the small plot (Ells and the shift's red/green
#: colour-blind reader); four families of two to four shades each keep every
#: pair at least about 12 colour-difference units (CIE76 dE) apart, normal
#: vision or simulated deuteranopia / protanopia (Machado 2009).  Within a family
#: the shade follows height in the insert, lighter higher, darker lower (the
#: drawing's CARTOON_MARKERS; F8 sits above F7):
#:   upper insert   F1 F2 F3 F4   blues
#:   separator      F5 F6 F8 F7   purples
#:   lower          F9 F10 F11    golds
#:   target cup     T1 T3         greys
#: Every family stays well clear of the violet vapour-pressure trace (VAPOR_RGB).
#: Magnet, M1 (top) to M5, L* 74 down to 32, orange to brown.
#: (tests/test_colourblind_palette.py checks the families, the order and the limits.)
FRIDGE_FAMILIES = (
    ("blue", ("F1", "F2", "F3", "F4")),
    ("purple", ("F5", "F6", "F8", "F7")),
    ("gold", ("F9", "F10", "F11")),
    ("grey", ("T1", "T3")),
)
FRIDGE_T = {
    "F1": (140, 205, 240), "F2": (70, 160, 225), "F3": (20, 110, 190), "F4": (15, 60, 130),
    "F5": (225, 150, 200), "F6": (190, 95, 160), "F7": (100, 20, 85), "F8": (145, 50, 120),
    "F9": (235, 200, 40), "F10": (175, 140, 0), "F11": (110, 85, 0),
    "T1": (160, 160, 160), "T3": (95, 95, 95),
}
#: the vapour-pressure temperature on the fridge thermometry plots (trend
#: history FRIDGE:VapT, the readout's Hi/Lo rule), drawn last so it shows over
#: the thermometers: where they meet it is the liquid (Elena Long, 2026-12-10).
#: Electric violet, not black (Ells, 2026-12-21: Phoebus 5.0.5 draws no dotted
#: trace on an XY plot, so a bright colour of its own instead): the colour
#: farthest from every fridge thermometer's, normal vision or simulated
#: deuteranopia / protanopia (closest CIE76 dE 78 / 44 / 52), and 5.6:1 as text
#: on white, so the Vapor-press. T readout's number is written in it too.
VAPOR_RGB = (150, 0, 255)
VAPOR_TRACE = ("Vapor-press. T", "VapT", VAPOR_RGB, 0)
MAGNET_T = {"M1": (237, 169, 45), "M2": (215, 136, 17), "M3": (190, 105, 0), "M4": (162, 76, 0),
            "M5": (132, 49, 0)}


def thermometer_pv(sensor: str) -> str:
    sub = "FRIDGE" if sensor.startswith("F") else "MAG"
    return f"{CRYO}:{sub}:{sensor}_TI"


def col(rgb):
    r, g, b = rgb
    return f'<color red="{r}" green="{g}" blue="{b}" alpha="255"/>'


def font(size, bold=False, italic=False):
    style = "BOLD_ITALIC" if bold and italic else "BOLD" if bold else "ITALIC" if italic else "REGULAR"
    return f'<font><font family="Liberation Sans" style="{style}" size="{size}.0"/></font>'


def _luminance(rgb):
    """WCAG relative luminance of an sRGB colour."""
    lin = [c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    """WCAG contrast ratio of two colours (1 to 21)."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def ink(rgb):
    """Readable text colour on a coloured background: dark text or white,
    whichever contrasts more (WCAG; Elena Long, 2026-12-21, for the
    thermometers' blue and orange shades, light to dark)."""
    return TEXT if contrast(rgb, TEXT) >= contrast(rgb, WHITE) else WHITE


_n = [0]


def _name(prefix):
    _n[0] += 1
    return f"{prefix}{_n[0]}"


def pvref(pv):
    """PV name as written on the screen: Channel Access, a formula PV ("=..."),
    or a local display variable ("loc://...")."""
    return pv if pv.startswith(("=", "loc://")) else f"ca://{pv}"


def total(*pvs):
    """Formula PV: the sum of several read-backs (e.g. Roots L + R flow)."""
    return "=" + "+".join(f"`ca://{pv}`" for pv in pvs)


FLOW_SEP = "UNH:GEN:CRYO:FLOW:SEP:SepFlow_SLM"
FLOW_L = "UNH:GEN:CRYO:FLOW:LEFT:LPump_SLM"
FLOW_R = "UNH:GEN:CRYO:FLOW:RIGHT:RPump_SLM"
MAGNET_LEVEL = "UNH:GEN:CRYO:MAG:LHE:Magnet_LI"
FRIDGE_LEVEL = "UNH:GEN:CRYO:FRIDGE:LHE:Fridge_LI"
#: Okabe-Ito blue for the helium levels and the separator flow; the Roots
#: flows orange and black, never red against green (Elena Long, 2026-12-21)
LHE_BLUE = OKABE_ITO["blue"]
FLOW_COLOURS = {"Separator": OKABE_ITO["blue"], "Roots L": OKABE_ITO["orange"], "Roots R": OKABE_ITO["black"]}


def rect(x, y, w, h, bg, line=None, line_width=1, corner=0, name=None, transparent=False, tooltip=None):
    border = (f"<line_width>{line_width}</line_width><line_color>{col(line)}</line_color>" if line
              else "<line_width>0</line_width>")
    corners = f"<corner_width>{corner}</corner_width><corner_height>{corner}</corner_height>" if corner else ""
    fill = "<transparent>true</transparent>" if transparent else f"<background_color>{col(bg)}</background_color>"
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    return (f'<widget type="rectangle" version="2.0.0"><name>{name or _name("Rect")}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>{border}{corners}{fill}{tip}</widget>")


def polygon(points, bg, line, line_width=2, name=None):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, y0 = min(xs), min(ys)
    pts = "".join(f'<point x="{px - x0}.0" y="{py - y0}.0"/>' for px, py in points)
    return (f'<widget type="polygon" version="2.0.0"><name>{name or _name("Polygon")}</name>'
            f"<x>{x0}</x><y>{y0}</y><width>{max(xs) - x0 + 1}</width><height>{max(ys) - y0 + 1}</height>"
            f"<points>{pts}</points><line_width>{line_width}</line_width><line_color>{col(line)}</line_color>"
            f"<background_color>{col(bg)}</background_color></widget>")


def dashed(x, y, w, rgb, name=None):
    """Horizontal dashed line."""
    return (f'<widget type="polyline" version="2.0.0"><name>{name or _name("Line")}</name>'
            f"<x>{x}</x><y>{y - 1}</y><width>{w}</width><height>3</height>"
            f'<points><point x="0.0" y="1.0"/><point x="{w}.0" y="1.0"/></points>'
            f"<line_width>2</line_width><line_color>{col(rgb)}</line_color><line_style>1</line_style></widget>")


def label(text, x, y, w, h, size=10, bold=False, fg=TEXT, bg=None, align=0, italic=False,
          tooltip=None, name=None, valign=1, wrap=False):
    back = (f"<background_color>{col(bg)}</background_color><transparent>false</transparent>" if bg
            else "<transparent>true</transparent>")
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    wrapping = "<wrap_words>true</wrap_words>" if wrap else ""
    return (f'<widget type="label" version="2.0.0"><name>{name or _name("Label")}</name>'
            f"<text>{escape(text)}</text><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(size, bold, italic)}<foreground_color>{col(fg)}</foreground_color>{back}"
            f"<horizontal_alignment>{align}</horizontal_alignment>"
            f"<vertical_alignment>{valign}</vertical_alignment>{wrapping}{tip}</widget>")


def update(pv, x, y, w, h, size=11, bold=False, fmt=None, prec=None, units=True, bg=WHITE, fg=TEXT,
           align=0, name=None, valign=None):
    extra = f"<format>{fmt}</format>" if fmt is not None else ""
    extra += f"<vertical_alignment>{valign}</vertical_alignment>" if valign is not None else ""
    extra += f"<precision>{prec}</precision>" if prec is not None else ""
    extra += "" if units else "<show_units>false</show_units>"
    return (f'<widget type="textupdate" version="2.0.0"><name>{name or _name("Upd")}</name>'
            f"<pv_name>{escape(pvref(pv))}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(size, bold)}<background_color>{col(bg)}</background_color>"
            f"<foreground_color>{col(fg)}</foreground_color>"
            f"<horizontal_alignment>{align}</horizontal_alignment>{extra}</widget>")


def tank(pv, x, y, w, h, lo, hi, name=None):
    """A level bar (Phoebus tank) of ``pv`` on a fixed lo..hi scale."""
    return (f'<widget type="tank" version="2.0.0"><name>{name or _name("Tank")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<scale_visible>false</scale_visible><limits_from_pv>false</limits_from_pv>"
            f"<minimum>{float(lo)}</minimum><maximum>{float(hi)}</maximum>"
            f"<fill_color>{col(LHE_BLUE)}</fill_color><empty_color>{col(GREY_FILL)}</empty_color></widget>")


def led(pv, x, y, size=16, *, valid_pv=None, on=STATUS_OK, off=OFF):
    """An LED with its on and off colours written out (Elena Long,
    2026-12-21): Phoebus's own default off colour is a dark green, which a
    red/green colour-blind eye cannot tell from on.  ``off=ALARM`` where off
    is a fault (a lost connection, a withheld permit), ``on=ALARM`` where on
    is (a quench)."""
    visibility = ""
    if valid_pv:
        visibility = ('<visible>false</visible><rules>'
                      '<rule name="Fresh readback only" prop_id="visible" out_exp="false">'
                      '<exp bool_exp="pv0 == 1 &amp;&amp; pvSev0 == 0"><value>true</value></exp>'
                      '<exp bool_exp="!(pv0 == 1 &amp;&amp; pvSev0 == 0)"><value>false</value></exp>'
                      f'<pv_name>ca://{valid_pv}</pv_name></rule></rules>')
    return (f'<widget type="led" version="2.0.0"><name>{_name("Led")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{size}</width>"
            f"<height>{size}</height><off_color>{col(off)}</off_color><on_color>{col(on)}</on_color>"
            f"{visibility}</widget>")


def open_button(text, bob, x, y, w=110, h=28, name=None, target="tab"):
    return (f'<widget type="action_button" version="3.0.0"><name>{name or _name("Open")}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f'<actions><action type="open_display"><file>{escape(bob)}</file><target>{target}</target>'
            f"<description>{escape(text)}</description></action></actions>"
            f"<text>{escape(text)}</text></widget>")


def write_button(text, pv, value, x, y, w, h, name, tooltip=None):
    """A button that writes ``value`` to ``pv`` (a Genesis logic PV, never an instrument)."""
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    return (f'<widget type="action_button" version="3.0.0"><name>{name}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f'<actions><action type="write_pv"><pv_name>ca://{escape(pv)}</pv_name>'
            f"<value>{escape(str(value))}</value><description>{escape(text)}</description></action></actions>"
            f"<text>{escape(text)}</text>{font(11, True)}{tip}</widget>")


def toggle(text, pv, x, y, w, h, name, tooltip=None):
    """An on/off button for a local display variable (loc://); its LED shows the state."""
    assert pv.startswith("loc://"), "the Panopticon's inputs write no Channel Access PV"
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    return (f'<widget type="bool_button" version="2.0.0"><name>{name}</name>'
            f"<pv_name>{escape(pv)}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<off_label>{escape(text)}</off_label><on_label>{escape(text)}</on_label>"
            f"<show_led>true</show_led>{font(11, True)}{tip}</widget>")


def entry(pv, x, y, w, h, name, tooltip=None):
    """A box the operator types a whole number into: a local display variable (loc://)."""
    assert pv.startswith("loc://"), "the Panopticon's inputs write no Channel Access PV"
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    return (f'<widget type="textentry" version="3.0.0"><name>{name}</name>'
            f"<pv_name>{escape(pv)}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(11, True)}<background_color>{col(WHITE)}</background_color><precision>0</precision>"
            f"<horizontal_alignment>1</horizontal_alignment><show_units>false</show_units>{tip}</widget>")


def logic_entry(pv, x, y, w, h, name, prec, tooltip=None):
    """A box the operator types a number into, written to a Genesis logic PV
    (the microwave supervisor's sweep settings), never an instrument's."""
    assert pv.startswith(f"{MW}:SUP:Sweep"), "only the supervisor's sweep settings are written from here"
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    return (f'<widget type="textentry" version="3.0.0"><name>{name}</name>'
            f"<pv_name>ca://{escape(pv)}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(11, True)}<background_color>{col(WHITE)}</background_color><precision>{prec}</precision>"
            f"<horizontal_alignment>1</horizontal_alignment><show_units>false</show_units>{tip}</widget>")


def uca_setpoint_entry(x, y, w, h, name):
    """The UCA supply's voltage setpoint (Ells, 2026-12-16): the same PV and
    rule as the Microwave and SPD1305X screens' Setpoint, typed into only while
    the supply is connected; the UCA IOC caps it at its max_voltage."""
    pv, comm = f"{MW}:PS:VSET_CMD", f"{MW}:PS:COMM"
    tip = ("UCA voltage setpoint (V): as on the Microwave screen and the SPD1305X screen; "
           "the UCA IOC caps it at its max_voltage. Enabled only while the supply is connected.")
    rule = ('<rules><rule name="Connected supply required" prop_id="enabled" out_exp="false">'
            '<exp bool_exp="pv0 == 1 &amp;&amp; pvSev0 == 0"><value>true</value></exp>'
            '<exp bool_exp="!(pv0 == 1 &amp;&amp; pvSev0 == 0)"><value>false</value></exp>'
            f"<pv_name>ca://{comm}</pv_name></rule></rules>")
    return (f'<widget type="textentry" version="3.0.0"><name>{name}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(11, True)}<background_color>{col(WHITE)}</background_color><precision>3</precision>"
            f"<horizontal_alignment>0</horizontal_alignment><show_units>false</show_units>"
            f"<enabled>false</enabled>{rule}<tooltip>{escape(tip)}</tooltip></widget>")


def frequency_setpoint_entry(x, y, w, h, name):
    """The microwave output frequency setpoint (Ells, 2026-12-16): the
    supervisor's OutputFrequency, typed in as on the Microwave Operator
    Supervisor screen; the supervisor refuses a frequency outside its window."""
    tip = ("Microwave output frequency setpoint (GHz): as on the Operator Supervisor screen; "
           "the supervisor refuses a frequency outside its window.")
    return (f'<widget type="textentry" version="3.0.0"><name>{name}</name>'
            f"<pv_name>ca://{MW}:SUP:OutputFrequency</pv_name><x>{x}</x><y>{y}</y><width>{w}</width>"
            f"<height>{h}</height>{font(11, True)}<background_color>{col(WHITE)}</background_color>"
            f"<precision>5</precision><horizontal_alignment>0</horizontal_alignment>"
            f"<show_units>false</show_units><tooltip>{escape(tip)}</tooltip></widget>")


def progress(pv, x, y, w, h, name, rgb, tooltip=None):
    """A 0-100 % bar."""
    tip = f"<tooltip>{escape(tooltip)}</tooltip>" if tooltip else ""
    return (f'<widget type="progressbar" version="2.0.0"><name>{name}</name>'
            f"<pv_name>{escape(pvref(pv))}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<limits_from_pv>false</limits_from_pv><minimum>0.0</minimum><maximum>100.0</maximum>"
            f"<fill_color>{col(rgb)}</fill_color>{tip}</widget>")


def card(title, x, y, w, h, key, link=None, more=()):
    """A titled card; link = (button text, .bob) adds a button in its header.
    more = ((text, .bob, widget name), ...): further header buttons, to the
    right of link's, in that order; the row ends at the card's right edge."""
    out = (rect(x, y, w, h, CARD, CARD_HEADER, name=f"Card_{key}")
           + rect(x, y, w, 26, CARD_HEADER, name=f"Card_{key}_Header")
           + label(title, x + 8, y + 1, w - 16, 24, 13, True, NAVY, name=f"Card_{key}_Title"))
    buttons = ([(link[0], link[1], f"Card_{key}_Link")] if link else []) + list(more)
    right = x + w - 4
    for text, bob, name in reversed(buttons):
        bw = 20 + 8 * len(text)
        out += open_button(text, bob, right - bw, y + 2, bw, 22, name=name)
        right -= bw + 4
    return out


def field(caption, pv, x, y, w, size=11, prec=None, fmt=None, units=True, bold=True, compact=False):
    """Caption above a read-back."""
    ch, vh = (13, 20) if compact else (15, 21)
    return label(caption, x, y, w, ch, 9, False, MUTED) + \
        update(pv, x, y + ch, w, vh, size, bold, fmt=fmt, prec=prec, units=units)


def inline(caption, pv, x, y, wl, wv, prec=None, fmt=None):
    """Caption left of a read-back, one line."""
    return label(caption, x, y, wl, 21, 9, False, MUTED) + \
        update(pv, x + wl, y, wv, 21, 10, True, fmt=fmt, prec=prec)


def placeholder(key, caption, x, y, w, what, compact=False):
    """A read-back Genesis does not have yet: caption above a grey box, no PV."""
    tip = f"{what}: {NOT_YET}"
    ch, vh = (13, 20) if compact else (15, 21)
    return label(caption, x, y, w, ch, 9, False, GREY_TEXT, tooltip=tip) + \
        label(NOT_YET, x, y + ch, w, vh, 9, False, GREY_TEXT, GREY_FILL, align=1, italic=True,
              tooltip=tip, name=f"Placeholder_{key}")


def placeholder_plot(key, title, x, y, w, h, what):
    """A trend or plot of an instrument Genesis does not read yet."""
    tip = f"{what}: {NOT_YET}"
    return (rect(x, y, w, h, GREY_FILL, GREY_LINE, name=f"Placeholder_{key}")
            + label(title, x + 6, y + 6, w - 12, 34, 10, True, GREY_TEXT, align=1, tooltip=tip, wrap=True)
            + label(NOT_YET, x + 6, y + h // 2 - 12, w - 12, 24, 12, False, GREY_TEXT, align=1, italic=True,
                    tooltip=tip))


def hist(group, key):
    """A trend-history array: UNH:GEN:HIST:<group>:<key> (TIME is the group's time base)."""
    return f"{HIST}:{group}:{key}"


#: time unit of each trend-history group (configs/target_physical/trend_history)
HIST_UNITS = {"MAG": "min", "FRIDGE": "min", "PRESS": "min", "POL": "min", "SHELLS": "min",
              "LEVEL": "min", "FLOW": "min", "CART": "min", "MAGNET": "min", "SIG": "min"}
#: how much each trend-history group keeps (its window), for the large views' notes
HIST_KEEPS = {"SHELLS": "2 days", "MAGNET": "2 h"}
HIST_KEEPS_DEFAULT = "6 h"


def history_plot(key, title, x, y, w, h, group, traces, axes, span, script=None,
                 font_size=9, title_size=10, line_width=2, legend=False):
    """An XY plot of trend-history arrays: x = the group's TIME (relative to
    now, negative, in HIST_UNITS[group]), shown from -span to 0.

    traces: (name, history key, rgb, axis); axes: (title, log, minimum, maximum).
    Linear y axes autoscale.  Log axes keep their fixed range: autoscaling a
    log axis breaks (a 1E-323 lower limit) as soon as a trace holds a 0.
    Unfilled history slots are NaN, so nothing is drawn there.
    The font sizes, line width and legend are for the large views."""
    small = f'<font family="Liberation Sans" style="REGULAR" size="{float(font_size)}"/>'
    fonts = f"<title_font>{small}</title_font><scale_font>{small}</scale_font>"
    unit = HIST_UNITS[group]
    xa = (f"<x_axis><title>Time ({unit}, 0 = now)</title><autoscale>false</autoscale>"
          f"<log_scale>false</log_scale><minimum>{-span}.0</minimum><maximum>0.0</maximum>"
          f"<show_grid>true</show_grid>{fonts}<visible>true</visible></x_axis>")
    def axis(t, log, lo, hi, auto=None):
        # a log axis autoscales only when asked: its group must publish
        # readings <= 0 as gaps (trend history positive_only)
        auto = (not log) if auto is None else auto
        return (f"<y_axis><title>{escape(t)}</title><autoscale>{str(auto).lower()}</autoscale>"
                f"<log_scale>{str(log).lower()}</log_scale>"
                f"<minimum>{lo}</minimum><maximum>{hi}</maximum><show_grid>true</show_grid>{fonts}"
                f"<visible>true</visible></y_axis>")
    ax = "".join(axis(*a) for a in axes)
    tr = "".join(
        f"<trace><name>{escape(n)}</name><x_pv>ca://{hist(group, 'TIME')}</x_pv>"
        f"<y_pv>ca://{hist(group, k)}</y_pv><axis>{a}</axis><trace_type>1</trace_type>"
        f"<color>{col(rgb)}</color><line_width>{line_width}</line_width><point_type>0</point_type>"
        f"<point_size>4</point_size><visible>true</visible></trace>" for n, k, rgb, a in traces)
    return (f'<widget type="xyplot" version="3.0.0"><name>Trend_{key}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<title>{escape(title)}</title>"
            f'<title_font><font family="Liberation Sans" style="BOLD" size="{float(title_size)}"/></title_font>'
            f"<show_toolbar>true</show_toolbar><show_legend>{str(legend).lower()}</show_legend>"
            f"{xa}<y_axes>{ax}</y_axes><traces>{tr}</traces>{script or ''}</widget>")


#: Elena Long (2026-10-24): on load, the fridge thermometry plot shows 0.5-10 K
#: when the lowest reading in its visible window is below 10 K, otherwise it
#: autoscales.  Runs once per screen load (the first time data is there), so
#: the operator's own zoom is never overridden.
FRIDGE_RANGE_SCRIPT = """from org.csstudio.display.builder.runtime.script import PVUtil
import math
if widget.getUserData("fridge_range_done") is None:
    times = PVUtil.getDoubleArray(pvs[0])
    start = widget.getPropertyValue("x_axis.minimum")
    lowest = None
    for pv in pvs[1:]:
        try:
            values = PVUtil.getDoubleArray(pv)
        except Exception:
            continue
        for i in range(min(len(values), len(times))):
            v = values[i]
            if times[i] >= start and not math.isnan(v) and not math.isinf(v) and v > 0:
                if lowest is None or v < lowest:
                    lowest = v
    if lowest is not None:
        widget.setUserData("fridge_range_done", True)
        if lowest < 10.0:
            widget.setPropertyValue("y_axes[0].autoscale", False)
            widget.setPropertyValue("y_axes[0].minimum", 0.5)
            widget.setPropertyValue("y_axes[0].maximum", 10.0)
"""


def fridge_range_script():
    pvs = [f'<pv_name trigger="true">ca://{hist("FRIDGE", "TIME")}</pv_name>']
    pvs += [f'<pv_name trigger="false">ca://{hist("FRIDGE", f"{s}_TI")}</pv_name>' for s in FRIDGE_T]
    return (f'<scripts><script file="EmbeddedPy"><text>{escape(FRIDGE_RANGE_SCRIPT)}</text>'
            f'{"".join(pvs)}</script></scripts>')


def key(x, y, items, wid):
    """Colour key under a trend (the legend widget is too large for these charts).
    Each name on a chip of its trace's colour, in dark or white text, whichever
    reads better (Elena Long, 2026-12-21): the light blues and oranges of the
    colour-blind-safe palette are hard to read as text on the card."""
    return "".join(label(text, x + i * wid, y, wid - 3, 14, 8, True, ink(rgb), bg=rgb, align=1)
                   for i, (text, rgb) in enumerate(items))


#: The NMR plot's sweep average (Elena Long, 2026-12-09).  Done by this
#: screen alone: the button, the sweep count, the fill bar and the averaged
#: line are local display variables ($(DID): this open screen only), so
#: nothing is written to any Channel Access PV, the fitter included; the
#: fits and every other screen keep single sweeps.
AVG_ON = "loc://nmrAvgOn$(DID)(0)"
AVG_N = "loc://nmrAvgN$(DID)(10)"
AVG_FILL = "loc://nmrAvgFill$(DID)(0)"
AVG_DATA = "loc://nmrAvgData$(DID)<VDoubleArray>(0)"
AVG_MAX_SWEEPS = 500
#: frequencies closer than this (MHz) are the same point: 1 Hz
AVG_AXIS_TOL_MHZ = 1e-6

#: Jython, run by the plot: pvs = DATA, FREQS_MHZ, AVG_ON, AVG_N (read),
#: AVG_FILL, AVG_DATA (written).  The average is kept in the plot's user data.
#: tests/test_panopticon_nmr_average.py runs this text in CPython.
NMR_AVERAGE_SCRIPT = """from org.csstudio.display.builder.runtime.script import PVUtil
import math
try:
    from jarray import array as _jarray
except ImportError:
    _jarray = None
MAX_SWEEPS = MAXSWEEPS
TOL = AXISTOL

def _array(pv):
    try:
        return [float(v) for v in PVUtil.getDoubleArray(pv)]
    except Exception:
        return []

def _number(pv, default):
    try:
        v = PVUtil.getDouble(pv)
    except Exception:
        return default
    if math.isnan(v) or math.isinf(v):
        return default
    return v

def _stamp(pv):
    try:
        return PVUtil.getTimeString(pv)
    except Exception:
        return None

def _clear(st):
    st["sweeps"] = []
    st["sum"] = None
    st["cnt"] = None
    st["axis"] = None

def _add(st, axis, sweep):
    same = st["axis"] is not None and len(st["axis"]) == len(axis)
    if same:
        for a, b in zip(st["axis"], axis):
            if abs(a - b) > TOL:
                same = False
                break
    if not same:
        # another frequency axis: sweeps on different axes can't be averaged
        _clear(st)
        st["axis"] = axis
        st["sum"] = [0.0] * len(axis)
        st["cnt"] = [0] * len(axis)
    st["sweeps"].append(sweep)
    for i, v in enumerate(sweep):
        if not math.isnan(v):
            st["sum"][i] += v
            st["cnt"][i] += 1

def _trim(st, n):
    while len(st["sweeps"]) > n:
        old = st["sweeps"].pop(0)
        for i, v in enumerate(old):
            if not math.isnan(v):
                st["sum"][i] -= v
                st["cnt"][i] -= 1

def _write(pv, value):
    try:
        pv.write(value)
    except Exception:
        pass

def _show_average(on):
    try:
        widget.setPropertyValue("traces[0].visible", not on)
        widget.setPropertyValue("traces[1].visible", on)
    except Exception:
        pass

st = widget.getUserData("nmr_average")
if st is None:
    st = {"on": False, "stamp": None, "fill": None, "shown": None}
    _clear(st)
    widget.setUserData("nmr_average", st)

on = _number(pvs[2], 0.0) != 0.0
n = int(_number(pvs[3], 10.0))
n = max(1, min(n, MAX_SWEEPS))
if not on:
    # off empties the average: the next On starts afresh
    _clear(st)
    st["on"] = False
    fill = 0.0
else:
    freqs = _array(pvs[1])
    data = _array(pvs[0])
    # a new sweep: a new time stamp (or, without one, new numbers)
    stamp = _stamp(pvs[0])
    if stamp is None:
        stamp = [v for v in data if not math.isnan(v)]
    if not st["on"] or stamp != st["stamp"]:
        npts = 0
        for f in freqs:
            if math.isnan(f):
                break
            npts += 1
        npts = min(npts, len(data))
        sweep = data[:npts]
        # a sweep with no numbers yet (no fit published) is not counted
        if [v for v in sweep if not math.isnan(v)]:
            _add(st, freqs[:npts], sweep)
    st["on"] = True
    st["stamp"] = stamp
    _trim(st, n)
    fill = 100.0 * len(st["sweeps"]) / n
    if st["sum"] is not None:
        full = len(freqs)
        mean = []
        for s, c in zip(st["sum"], st["cnt"]):
            mean.append(s / c if c > 0 else float("nan"))
        mean.extend([float("nan")] * max(0, full - len(mean)))
        _write(pvs[5], _jarray(mean, "d") if _jarray is not None else mean)
if fill != st["fill"]:
    _write(pvs[4], fill)
    st["fill"] = fill
if on != st["shown"]:
    _show_average(on)
    st["shown"] = on
""".replace("MAXSWEEPS", str(AVG_MAX_SWEEPS)).replace("AXISTOL", repr(AVG_AXIS_TOL_MHZ))


def nmr_plot(x, y, w, h):
    # The processed NMR signal only, as a line (Elena Long, 2026-10-24).
    # Two traces (Elena Long, 2026-12-09): the fitter's newest sweep, and the
    # screen's own running average of the last N; the Average button shows
    # one or the other (NMR_AVERAGE_SCRIPT).
    # Phoebus reads the fitter's waveforms at their full length; the fitter
    # pads FREQS_MHZ with NaN, so the line ends with the sweep (it used to be
    # points, when the zero tail drew a line back to 0 MHz).
    def trace(name, y_pv, rgb, size, visible=True):
        return (f"<trace><name>{name}</name><x_pv>ca://{FIT}:FREQS_MHZ</x_pv><y_pv>{escape(y_pv)}</y_pv>"
                f"<axis>0</axis><trace_type>1</trace_type><color>{col(rgb)}</color>"
                f"<line_width>2</line_width><point_type>0</point_type><point_size>{size}</point_size>"
                f"<visible>{str(visible).lower()}</visible></trace>")
    pv_list = "".join(f'<pv_name trigger="{t}">{escape(pv)}</pv_name>'
                      for pv, t in ((f"ca://{FIT}:DATA", "true"), (f"ca://{FIT}:FREQS_MHZ", "false"),
                                    (AVG_ON, "true"), (AVG_N, "true"), (AVG_FILL, "false"),
                                    (AVG_DATA, "false")))
    script = (f'<scripts><script file="EmbeddedPy" check_connections="false">'
              f"<text>{escape(NMR_AVERAGE_SCRIPT)}</text>{pv_list}</script></scripts>")
    return (f'<widget type="xyplot" version="3.0.0"><name>NMR_Signal</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<title></title><show_toolbar>true</show_toolbar><show_legend>false</show_legend>"
            # x and y autoscale (Elena Long, 2026-10-24): the fitter pads the
            # unused tail of FREQS_MHZ with NaN, so the range fits the sweep
            f"<x_axis><title>Frequency (MHz)</title><autoscale>true</autoscale><minimum>31.9</minimum>"
            f"<maximum>33.1</maximum><log_scale>false</log_scale><show_grid>true</show_grid></x_axis>"
            f"<y_axes><y_axis><title>Signal (arb.)</title><autoscale>true</autoscale><minimum>0.0</minimum>"
            f"<maximum>1.0</maximum><log_scale>false</log_scale><show_grid>true</show_grid>"
            f"<on_right>false</on_right></y_axis></y_axes>"
            f"<traces>{trace('processed NMR', f'ca://{FIT}:DATA', NMR_RGB, 3)}"
            f"{trace('processed NMR (average)', AVG_DATA, NMR_RGB, 3, visible=False)}</traces>{script}</widget>")


# ------------------------------------------------------------------ panels
#: the header's screen buttons, left to right (paths from this screen's folder)
HEADER_SCREENS = (("Cryo", "genesis_cryo.bob"), ("Microwave", "genesis_microwave.bob"),
                  ("ssRF", "genesis_ssrf.bob"), ("NMR fitter", "genesis_ssrf_fitter.bob"),
                  ("Magnet", "genesis_magnet.bob"), ("Archive", "../archive_2/gui/overview.bob"))


def header():
    w = [rect(0, 0, W, 44, NAVY_DARK, name="Header"),
         label("UNH Genesis - Panopticon", 14, 2, 340, 26, 18, True, WHITE, name="Title"),
         label("Polarized-target overview (read-only)", 15, 26, 340, 16, 9, False, WHITE)]
    for i, (cap, pv, wv) in enumerate((("Target state", f"{CRYO}:STATE:production", 120),
                                       ("Safety", f"{CRYO}:SAFE:Safe_State", 120),
                                       ("Alarms", f"{CRYO}:ALARM:Alarm_Count", 60),
                                       ("Worst", f"{CRYO}:ALARM:Alarm_Worst", 100),
                                       ("First alarm", f"{CRYO}:ALARM:Alarm_First", 300))):
        x = 380 + sum((130, 150, 70, 110)[:i])
        if cap == "Safety":
            # a withheld permit is an alarm, as on the Cryo screen (Elena Long, 2026-12-21)
            w.append(led(f"{CRYO}:SAFE:Safe_Permit", x, 21, 18, off=ALARM))
            x += 22
        w.append(label(cap, x, 2, wv, 16, 9, False, WHITE))
        w.append(update(pv, x, 19, wv, 22, 10, True))
    # Archive: Ben's archive_2 viewer (recording state, save rate, history,
    # burns), in this Phoebus as a tab (Issue #9, 2026-12-16)
    for i, (text, bob) in enumerate(HEADER_SCREENS):
        w.append(open_button(text, bob, 1229 + i * 111, 8, 104, 28))
    return w


#: the Magnet Space plots, on the Panopticon and in their large views
MAGNET_LEVEL_TITLE = "Magnet LHe level (in)"
MAGNET_LEVEL_TRACES = [("Magnet LHe", "Magnet_LI", LHE_BLUE, 0)]
MAGNET_LEVEL_AXIS = ("in", False, 0, 31)
MAGNET_T_TITLE = "Magnet thermometry (K)"
MAGNET_T_TRACES = [(s, f"{s}_TI", c, 0) for s, c in MAGNET_T.items()]
MAGNET_T_AXIS = ("K", False, 0, 10)


def magnet_space():
    x, y = 4, 48
    # Level and Thermometry open those plots full size (Elena Long,
    # 2026-12-08; the magnet controller is the Superconducting Magnet card's
    # Magnet button, and the header's)
    w = [card("Magnet Space", x, y, 610, 232, "Magnet",
              more=tuple((k, v["path"].name, f"Card_Magnet_{k}") for k, v in LARGE_VIEWS.items()
                         if v["card"] == "Magnet"))]
    w.append(history_plot("MagnetLevel", MAGNET_LEVEL_TITLE, 12, 80, 160, 192, "LEVEL",
                          MAGNET_LEVEL_TRACES, [MAGNET_LEVEL_AXIS], 40))
    w.append(history_plot("MagnetThermometry", MAGNET_T_TITLE, 178, 80, 330, 176, "MAG",
                          MAGNET_T_TRACES, [MAGNET_T_AXIS], 15))
    w.append(key(196, 258, list(MAGNET_T.items()), 60))
    # magnet LHe level bar: 0-31 inch, alarm at 20", magnet top at 16.5"
    top, h = 100, 136
    w.append(label("Level (in)", 522, 80, 88, 18, 10, True, MUTED))
    w.append(tank(MAGNET_LEVEL, 530, top, 28, h, 0, 31, name="MagnetLevelBar"))
    for inch, rgb, text in ((20.0, ALARM, '20" alarm'), (16.5, REFERENCE, '16.5" top')):
        yy = top + h - round(inch / 31.0 * h)
        w.append(rect(526, yy, 36, 2, rgb))
        w.append(label(text, 564, yy - 8, 50, 16, 8, True, rgb))
    w.append(field("Magnet LHe level", MAGNET_LEVEL, 518, 240, 92, 11, prec=1, fmt=1))
    return w


#: live entries carry (format, precision): 1 = decimal, 2 = exponential
FRIDGE_READOUTS = (
    ("live", FRIDGE_LEVEL, "Fridge LHe (in)", (1, 1)),
    ("vapor", None, "Vapor-press. T (K)", None),
    ("live", f"{CRYO}:CELL:Cell_PI", "Mano. Hi (Torr)", (2, 3)),
    ("live", f"{CRYO}:VAC:LOW:Mano_PI", "Mano. Lo (Torr)", (2, 3)),
    ("live", f"{HIST}:PRESS:Pump_Torr_NOW", "Roots top (Torr)", (2, 3)),
    ("live", f"{HIST}:PRESS:OVC_Torr_NOW", "Roots bottom (Torr)", (2, 3)),
    ("placeholder", "Pirani", "Pirani", "Pirani gauge"),
    ("live", FLOW_SEP, "Separator flow (slm)", (1, 2)),
    ("live", total(FLOW_L, FLOW_R), "Roots total (slm)", (1, 2)),
    ("live", FLOW_L, "Roots L flow (slm)", (1, 2)),
    ("live", FLOW_R, "Roots R flow (slm)", (1, 2)),
)


#: the Fridge Space pressures plot, on the Panopticon and in its large view.
#: The history IOC converts the TPG 262 from its display unit to Torr
#: (Pump_Torr, OVC_Torr).  1-1000 Torr, log (Elena Long, 2026-10-24).
PRESSURES_TITLE = "Pressure"            # Ells, 2026-12-16 (was "Pressures (Torr, log)")
#: Okabe-Ito colours, no red against green (Elena Long, 2026-12-21; were
#: orange, green, magenta and purple)
PRESSURE_TRACES = [("Mano. Hi", "Cell_PI", OKABE_ITO["orange"], 0),
                   ("Mano. Lo", "Mano_PI", OKABE_ITO["blue"], 0),
                   ("Roots top", "Pump_Torr", OKABE_ITO["reddish purple"], 0),
                   ("Roots bottom", "OVC_Torr", OKABE_ITO["black"], 0)]
# autoscaled by default (Ells, 2026-12-21); safe on the log axis because the
# trend history's PRESS group publishes readings <= 0 as gaps (positive_only)
PRESSURE_AXIS = ("Torr", True, 1, 1000, True)
#: the live reading beside each trace in the large view (as in FRIDGE_READOUTS)
PRESSURE_NOW = {"Cell_PI": f"{CRYO}:CELL:Cell_PI", "Mano_PI": f"{CRYO}:VAC:LOW:Mano_PI",
                "Pump_Torr": f"{HIST}:PRESS:Pump_Torr_NOW", "OVC_Torr": f"{HIST}:PRESS:OVC_Torr_NOW"}

#: the Fridge Space flows plot, on the Panopticon and in its large view
FLOWS_TITLE = "Flows (slm)"
FLOW_TRACES = [(n, k, FLOW_COLOURS[n], 0) for n, k in (("Separator", "SepFlow_SLM"),
                                                       ("Roots L", "LPump_SLM"),
                                                       ("Roots R", "RPump_SLM"))]
FLOW_AXIS = ("slm", False, 0, 10)
FLOW_NOW = {"SepFlow_SLM": FLOW_SEP, "LPump_SLM": FLOW_L, "RPump_SLM": FLOW_R}
#: boil-off heat, (Roots L + R) x 59.5 mW/slm, served by the trend history
#: (FLOW:Roots_mW, never the separator); only in the Flows view, not on the
#: Panopticon yet (Elena Long, 2026-12-08)
HEAT = f"{HIST}:FLOW:Roots_mW"
#: the heat vermillion, its baseline grey (Elena Long, 2026-12-21; the heat was red)
HEAT_RGB, BASE_RGB = OKABE_ITO["vermillion"], (110, 110, 110)


def flows_heat():
    """The Flows view's boil-off heat: a plot under the flows, with the
    baseline drawn, and the numbers and Set baseline button beside it."""
    w = [history_plot("FlowsHeat", "Boil-off heat, Roots L + R (mW)", 10, 496,
                      (PICTURE_X - 20) if "Flows" in PICTURE_VIEWS else 1090, LARGE_H - 506, "FLOW",
                      [("Roots L + R heat", "Roots_mW", HEAT_RGB, 0),
                       ("Baseline", "Roots_mW_BASE_LINE", BASE_RGB, 0)],
                      [("mW", False, 0, 1000)], 60, font_size=12, title_size=14, line_width=3, legend=True),
         label("Boil-off heat", 1112, 506, 278, 24, 14, True, NAVY),
         label("Roots L + R flow x 59.5 mW/slm; the separator is not included", 1112, 530, 278, 30, 9,
               False, MUTED, wrap=True, valign=0)]
    rows = (("Now (mW)", f"{HEAT}_NOW", HEAT_RGB, 18, "Heat_Now"),
            ("Baseline (mW)", f"{HEAT}_BASE", BASE_RGB, 14, "Heat_Base"),
            ("Change since baseline (mW)", f"{HEAT}_DELTA", TEXT, 18, "Heat_Delta"))
    y = 564
    for caption, pv, rgb, size, name in rows:
        w.append(label(caption, 1112, y, 278, 16, 10, True, rgb))
        w.append(update(pv, 1112, y + 16, 278, 32, size, True, fmt=1, prec=0, name=name))
        y += 54
    w.append(write_button("Set baseline = now", f"{HEAT}_SET_BASE", 1, 1112, y + 4, 278, 32, "Heat_Set_Base",
                          tooltip="The baseline becomes the boil-off heat now; the change since then is the "
                                  "heat added (e.g. press just before turning a source on)"))
    return w

#: the Shells Space vacuum plot, on the Panopticon and in its large view
SHELLS_TITLE = "Shells"                 # Ells, 2026-12-16 (was "Shells (insulating) vacuum, log")
SHELLS_TRACES = [("IONIVAC", "Ion_PI", OKABE_ITO["blue"], 0)]       # Okabe-Ito (2026-12-21)
SHELLS_AXIS = ("Torr", True, 1e-8, 1e-3)


#: the large views of the Fridge, Magnet and Shells Space plots, opened from their
#: card's header (operator requests and Elena Long, 2026-12-08): the card,
#: file, title, the plot (key, title, history group, traces, axis, window in
#: min), the readings now ({history key: PV}), their unit and (format,
#: precision), as the Panopticon shows them
LARGE_VIEWS = {
    "Pressures": dict(card="Fridge", path=PRESSURES_LARGE, title="Fridge pressures", what="pressures",
                      plot=("FridgePressuresLarge", PRESSURES_TITLE, "PRESS", PRESSURE_TRACES, PRESSURE_AXIS, 60),
                      now=PRESSURE_NOW, unit="Torr", fmt=(2, 3)),
    "Flows": dict(card="Fridge", path=FLOWS_LARGE, title="Fridge flows", what="flows",
                  plot=("FlowsLarge", FLOWS_TITLE, "FLOW", FLOW_TRACES, FLOW_AXIS, 60),
                  now=FLOW_NOW, unit="slm", fmt=(1, 2), plot_h=436, extra=flows_heat),
    "Level": dict(card="Magnet", path=MAGNET_LEVEL_LARGE, title="Magnet LHe level", what="LHe level",
                  plot=("MagnetLevelLarge", MAGNET_LEVEL_TITLE, "LEVEL", MAGNET_LEVEL_TRACES,
                        MAGNET_LEVEL_AXIS, 40),
                  now={"Magnet_LI": MAGNET_LEVEL}, unit="in", fmt=(1, 1)),
    "Thermometry": dict(card="Magnet", path=MAGNET_THERMOMETRY_LARGE, title="Magnet thermometry",
                        what="thermometry",
                        plot=("MagnetThermometryLarge", MAGNET_T_TITLE, "MAG", MAGNET_T_TRACES, MAGNET_T_AXIS, 15),
                        now={f"{s}_TI": thermometer_pv(s) for s in MAGNET_T}, unit="K", fmt=(1, 3)),
    "Pressure": dict(card="Shells", path=SHELLS_LARGE, title="Shells vacuum", what="vacuum",
                     plot=("ShellsVacuumLarge", SHELLS_TITLE, "SHELLS", SHELLS_TRACES, SHELLS_AXIS, 60),
                     now={"Ion_PI": f"{CRYO}:ION:Ion_PI"}, unit="Torr", fmt=(2, 2)),
}


def fridge_space():
    x, y = 4, 284
    # Pressures and Flows: those plots full size, as they are small here
    # (operator requests; Elena Long, 2026-12-08: beside Fridge in the
    # header).  In a tab, like every Genesis link; drag the tab out of
    # Phoebus to make it a separate window.
    w = [card("Fridge Space", x, y, 610, 410, "Fridge", ("Fridge", "genesis_cryo_fridge.bob"),
              more=tuple((k, v["path"].name, f"Card_Fridge_{k}") for k, v in LARGE_VIEWS.items()
                         if v["card"] == "Fridge"))]
    w.append(history_plot("Flows", FLOWS_TITLE, 12, 314, 170, 136, "FLOW", FLOW_TRACES, [FLOW_AXIS], 60))
    w.append(key(12, 451, [("Sep.", FLOW_COLOURS["Separator"]), ("Roots L", FLOW_COLOURS["Roots L"]),
                           ("Roots R", FLOW_COLOURS["Roots R"])], 56))
    w.append(history_plot("FridgePressures", PRESSURES_TITLE, 12, 470, 170, 194, "PRESS",
                          PRESSURE_TRACES, [PRESSURE_AXIS], 60))
    colours = {name: rgb for name, _k, rgb, _axis in PRESSURE_TRACES}
    w.append(key(12, 666, [("Mano. Hi", colours["Mano. Hi"]), ("Mano. Lo", colours["Mano. Lo"])], 84))
    w.append(key(12, 680, [("Roots top", colours["Roots top"]), ("Roots bot.", colours["Roots bottom"])], 84))
    w.append(history_plot("FridgeThermometry", "Thermometry", 188, 314, 282, 224, "FRIDGE",
                          [(s, f"{s}_TI", c, 0) for s, c in FRIDGE_T.items()] + [VAPOR_TRACE],
                          [("K", False, 0, 300)], 40,       # linear (Elena Long, 2026-10-24)
                          script=fridge_range_script()))
    w.append(history_plot("FridgeLevel", "Fridge LHe level (in)", 188, 544, 282, 142, "LEVEL",
                          [("Fridge LHe", "Fridge_LI", LHE_BLUE, 0)], [("in", False, 0, 10)], 360))
    for i, (kind, ref, caption, what) in enumerate(FRIDGE_READOUTS):
        yy = 314 + i * 34
        if kind == "live":
            fmt, prec = what
            w.append(field(caption, ref, 476, yy, 132, 10, prec=prec, fmt=fmt,
                           units=not ref.startswith("="), compact=True))
        elif kind == "vapor":
            w.append(vapor_readout(caption, 476, yy, 132))
        else:
            w.append(placeholder(ref, caption, 476, yy, 132, what, compact=True))
    return w


def shells_space():
    x, y = 4, 698
    # Pressure opens the vacuum plot full size (Elena Long, 2026-12-08)
    w = [card("Shells Space", x, y, 304, 213, "Shells",
              more=tuple((k, v["path"].name, f"Card_Shells_{k}") for k, v in LARGE_VIEWS.items()
                         if v["card"] == "Shells"))]
    w.append(history_plot("ShellsVacuum", SHELLS_TITLE, 12, 728, 214, 176, "SHELLS",
                          SHELLS_TRACES, [SHELLS_AXIS], 60))
    w.append(field("IONIVAC", f"{CRYO}:ION:Ion_PI", 232, 728, 72, 10, prec=2, fmt=2))
    w.append(field("Gauge comm", f"{CRYO}:ION:COMM", 232, 772, 72, 9, bold=False))
    return w


def lab_space():
    x, y = 312, 698
    w = [card("Lab Space", x, y, 302, 213, "Lab")]
    w.append(placeholder_plot("LabTrend", "Lab thermocouples (1 day)", 320, 728, 170, 176,
                              "Lab thermocouples"))
    for i, (key, caption) in enumerate((("BackingPumpL", "Backing pump L"), ("BackingPumpR", "Backing pump R"),
                                        ("VMETemp", "VME temp"), ("SeparatorHeater", "Separator heater"))):
        w.append(placeholder(key, caption, 496, 728 + i * 42, 112, f"Lab thermocouple: {caption}"))
    return w


#: Heat exchanger: two stacks of plates on the fridge column, with the
#: separator can in the gap between them.  The as-built counts and spacer
#: lengths: 5 upper plates on 1.94" spacers, 10 lower plates (6 middle + 4
#: lower) on 0.75" spacers, so the lower stack's pitch is about 2.6 times
#: tighter.  (count, y of the first plate, pitch in px)
UPPER_HX = (5, 414, 26)
LOWER_HX = (10, 700, 10)
#: Fridge parts' diameters (as built, in drawing px at the insert's inch
#: scale, 13.2 px/in): upper HX plates 6.375", middle 6.9" (the first 6 of
#: the lower stack), lower 4.84" (its last 4), pumping (main support) tube
#: 1.75", separator can 4.0" across and 7.0" tall (5.75" body + 2 heads),
#: inside the fridge column, around the pumping tube
UPPER_PLATE_W, MIDDLE_PLATE_W, LOWER_PLATE_W, N_MIDDLE = 84, 91, 64, 6
PUMP_TUBE_W = 23
SEPARATOR = (874, 580, 53, 93)           # x, y, width, height

#: Insert drawing: each thermometer's marker sits at the sensor's physical
#: position (x, y) on the fridge insert or magnet, top to bottom: F1 on the
#: pump-out line, F2 at the flange above the upper heat-exchanger stack, F3
#: (left) and F4 (right) just below that stack, F5 just above the separator
#: can and F6 just below it, F8 ABOVE F7 at the top of the lower stack, F9
#: and F10 in it, F11 just below it at the bottom of the fridge column, then
#: T1 and T3 in the target cup (nose); M1-M5 run down the magnet coil.  The
#: readout boxes stand in a column on the right, joined to their markers by
#: leader lines.
CARTOON_MARKERS = {
    # F1 inside the upper insert, halfway from its wall to the pumping tube;
    # F3 under the lowest upper plate; F5 / F6 on the separator's top / bottom
    "F1": (942, 298), "F2": (873, 403), "F3": (870, 527), "F4": (935, 540), "F5": (893, 579),
    "F6": (913, 673), "F8": (913, 702), "F7": (877, 712), "F9": (891, 745), "F10": (927, 765),
    "F11": (873, 800), "T1": (900, 925), "T3": (900, 1000),
    # magnet sensors, right side of the magnet LHe space: M1 on the highest neck baffle,
    # M2 on the lowest neck baffle (top of the belly), M3 on the magnet-support
    # baffle at 16.5", M4 on the solenoid's wrap a fifth of the way down, M5 at its bottom
    "M1": (985, 376), "M2": (985, 579), "M3": (985, 801), "M4": (960, 0), "M5": (960, 0),
}

#: Magnet LHe space (inches on the depth scale, 15 px/in, radii about the
#: insert axis x=900): a 12"-wide bore holds the solenoid up to the 16.5"
#: magnet-support baffle; above it the 16"-wide belly up to 31.5", then the
#: 13"-wide neck with 5 baffles whose spacing grows upward (as built: 31.6,
#: 33.5, 36.4, 40.4, 45.4"), drawn to scale up to the top flange at 51.5".  The solenoid: 4" bore, 7" outside, 0.9-16.0" (its top just
#: under the support baffle).
AXIS_X = 900
BORE_HALF, BELLY_HALF, NECK_HALF = 90, 120, 98
BELLY_IN, NECK_IN = (16.5, 31.5), 31.5
NECK_TOP_IN = 51.5                      # the dewar's top flange; the fridge's top plate sits on it
NECK_BAFFLES_IN = (31.6, 33.5, 36.4, 40.4, 45.4)
SOLENOID_IN = (1.7, 16.3)        # 14.6" long, centred on the magnet centre (9.0")
SOLENOID_ID_HALF, SOLENOID_OD_HALF = 30, 52
COPPER = (184, 115, 51)
READOUT_X, READOUT_GAP = 1026, 24      # sensor label at x, box at x + 22; minimum box spacing
LEADER = (50, 50, 50)

# depth scale for the magnet LHe level: 0" at y=1060, 15 px per inch
#: One inch scale for the fridge and the magnet, fixed by two constraints:
#: the dewar's top flange (51.5" above the LHe space's floor) is the
#: insert's lower dark bar, its HX flange (y 408), and the target cup's
#: centre (y 970) is the magnet's centre, 42.5" below the top flange.
FLANGE_Y, CUP_CENTRE_Y = 408, 970
MAGNET_CENTRE_IN = 51.5 - 42.5
PX_PER_INCH = (CUP_CENTRE_Y - FLANGE_Y) / (51.5 - MAGNET_CENTRE_IN)
LEVEL_Y0 = FLANGE_Y + 51.5 * PX_PER_INCH


def level_y(inches):
    """Screen y of a height on the magnet LHe depth scale."""
    return round(LEVEL_Y0 - inches * PX_PER_INCH)


def neck_baffle_ys():
    """The neck baffles' y, bottom to top, at their true heights."""
    return [level_y(b) for b in NECK_BAFFLES_IN]


def leader(points, rgb=LEADER, name=None):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, y0 = min(xs), min(ys)
    pts = "".join(f'<point x="{px - x0}.0" y="{py - y0}.0"/>' for px, py in points)
    return (f'<widget type="polyline" version="2.0.0"><name>{name or _name("Leader")}</name>'
            f"<x>{x0}</x><y>{y0}</y><width>{max(xs) - x0 + 1}</width><height>{max(ys) - y0 + 1}</height>"
            f"<points>{pts}</points><line_width>1</line_width><line_color>{col(rgb)}</line_color></widget>")





#: The insert is drawn in its own coordinates (the numbers above and in
#: _insert_drawing) and placed on the screen scaled by INSERT_SCALE about the
#: point INSERT_SRC -> INSERT_DST, keeping all its proportions.
INSERT_SRC = (726, 176)
INSERT_DST = (622, 152)
INSERT_SCALE = 0.82
MARKER = 9                               # marker square on screen (px)


def to_screen(x, y):
    (sx, sy), (dx, dy), s = INSERT_SRC, INSERT_DST, INSERT_SCALE
    return dx + (x - sx) * s, dy + (y - sy) * s


def level_inches(y):
    """Height on the magnet LHe depth scale (inches) of a SCREEN y."""
    src_y = INSERT_SRC[1] + (y - INSERT_DST[1]) / INSERT_SCALE
    return (LEVEL_Y0 - src_y) / PX_PER_INCH


def _place(widget_xml):
    """Move one drawing widget to the screen: shapes scale, text keeps its size."""
    el = ET.fromstring(widget_xml)
    x, y = float(el.findtext("x")), float(el.findtext("y"))
    nx, ny = to_screen(x, y)
    el.find("x").text, el.find("y").text = str(round(nx)), str(round(ny))
    if el.get("type") in ("rectangle", "polygon", "polyline"):
        for tag in ("width", "height"):
            el.find(tag).text = str(max(1, round(float(el.findtext(tag)) * INSERT_SCALE)))
        for pt in el.iter("point"):
            pt.set("x", f"{float(pt.get('x')) * INSERT_SCALE:.1f}")
            pt.set("y", f"{float(pt.get('y')) * INSERT_SCALE:.1f}")
    return ET.tostring(el, encoding="unicode")


def _box(widget_xml):
    el = ET.fromstring(widget_xml)
    x, y = int(el.findtext("x")), int(el.findtext("y"))
    return el.findtext("name"), (x, y, x + int(el.findtext("width")), y + int(el.findtext("height")))


#: M4 is on the coil's yellow protective wrap, about a fifth of the way down
#: from the coil's top (inside its upper quarter), not on the blue rim at the
#: top: July 2020 magnet thermometer photos (Elena Long, 2026-12-08)
M4_DOWN_COIL = 0.2

#: markers that sit on (above) or hang from (below) a drawn part, or at its
#: top / bottom edge, or (a number) that fraction of the way down it
ATTACH = {"M4": (M4_DOWN_COIL, "Coil_R"), "M5": ("bottom", "Coil_R"), "M1": ("above", "Magnet_Baffle_N5"), "F3": ("below", "Baffle_U5"), "F5": ("above", "Shape_Separator"),
          "F6": ("below", "Shape_Separator"), "M2": ("above", "Magnet_Baffle_N1"),
          "M3": ("above", "Magnet_Baffle_Support")}

#: readout columns (screen), right of the insert: fridge and cup sensors,
#: and the magnet sensors set off further right; leader lines turn at ELBOW
F_COLUMN, M_COLUMN, ELBOW = 902, 926, 884
#: thin dark parts a leader line must not run along (it would vanish)
DARK_PARTS = re.compile(r"^(Baffle_|Magnet_Baffle_|Shape_Separator|Shape_PumpOut|Shape_Flange|Shape_Head_Plate)")


def runs_along(y, x0, x1, boxes):
    """Does a horizontal line at y from x0 to x1 run along or inside a thin dark part?"""
    lo, hi = min(x0, x1), max(x0, x1)
    for name, (bx0, by0, bx1, by1) in boxes.items():
        if not DARK_PARTS.match(name) or min(hi, bx1) - max(lo, bx0) <= 3:
            continue
        if by1 - by0 <= 14:
            if by0 - 1 <= y <= by1 + 1:
                return True
        elif abs(y - by0) <= 2 or abs(y - by1) <= 2:
            return True
    return False


def route(mx, my, elbow, ends, boxes, taken, markers=()):
    """Leader from a marker to its value box: across to the elbow, then to the
    box.  The run across is straight when clear, else a short diagonal step
    first to the nearest clear height (upward first: lines are routed top to
    bottom, so this keeps them in the boxes' order).  Clear means: not along a
    thin dark part, not on a run already taken, not through another marker."""
    def clear(y, x0):
        if runs_along(y, x0, elbow, boxes):
            return False
        if any(abs(y - ty) <= 2 and min(elbow, tx1) - max(x0, tx0) > 0 for ty, tx0, tx1 in taken):
            return False
        return not any(by0 - 1 <= y <= by1 + 1 and min(elbow, bx1) - max(x0, bx0) > 0
                       for bx0, by0, bx1, by1 in markers)

    if clear(my, mx):
        taken.append((my, mx, elbow))
        return [(mx, my), (elbow, my)] + ends
    for d in (-1, -2, -3, -4, -5, -6, -7, -8, 1, 2, 3, 4, 5, 6, -9, -10, 7, 8, 9, 10, -12, 12):
        if clear(my + d, mx + 10):
            taken.append((my + d, mx + 10, elbow))
            return [(mx, my), (mx + 10, my + d), (elbow, my + d)] + ends
    raise ValueError(f"no clear leader route from {mx}, {my}")


def insert_cartoon():
    x, y = 618, 48
    # Elena Long (2026-10-24): the material is set on the Cryo Safety screen;
    # a header button gets there in one click
    w = [card("Target insert", x, y, 380, 863, "Insert", ("Set target material", "genesis_cryo_safety.bob"))]
    # target selectors
    w.append(field("Target material", f"{CRYO}:STATE:material", 626, 76, 180, 11))
    w.append(field("Fitter material", f"{FIT}:MATERIAL_RBV", 812, 76, 180, 11))
    w.append(field("Dopant (MW supervisor)", f"{MW}:SUP:Dopant", 626, 112, 180, 11))
    w.append(placeholder("TargetStick", "Target stick", 812, 112, 180, "Target stick selection"))
    drawing = [_place(d) for d in _insert_drawing()]
    boxes = dict(_box(d) for d in drawing)
    # thermometers: marker, leader line, readout box (screen coordinates)
    half = MARKER / 2
    marks = {}
    for sensor, (mx, my) in CARTOON_MARKERS.items():
        cx, cy = to_screen(mx, my)
        if sensor in ATTACH:
            side, part = ATTACH[sensor]
            top, bottom = boxes[part][1], boxes[part][3]
            cy = (round(top + side * (bottom - top)) if isinstance(side, float) else
                  {"above": top - half, "below": bottom + half, "top": top, "bottom": bottom}[side])
        marks[sensor] = (round(cx), cy)
    # the fridge's liquid, just above the can and the nose (Elena Long, 2026-11-04)
    can_fill, nose_fill = fridge_fill(boxes["Shape_Fridge_Can"], boxes["Shape_Nose"], marks)
    for d in drawing:
        w.append(d)
        if "<name>Shape_Fridge_Can</name>" in d:
            w.append(can_fill)
        elif "<name>Shape_Nose</name>" in d:
            w.append(nose_fill)
    # the separator flow inside the can (Elena Long, 2026-12-09): whole slm to
    # fit its width, a caption above and the unit below.  Screen coordinates:
    # the drawing's text keeps its size while the shapes scale.
    # The box is 75% of the can's inner width x 18 px, centred on the can, the
    # number at full size in the middle of it (Elena Long, 2026-12-09).
    x0, y0, x1, y1 = boxes["Shape_Separator"]
    sw = x1 - x0
    bw, bh = round(0.75 * (sw - 6)), round(0.75 * 18)
    bx, by = round((x0 + x1 - bw) / 2), round((y0 + y1 - bh) / 2)
    w.append(label("Sep.Flow", x0 + 1, by - 13, sw - 2, 12, 7, True, (0, 0, 0), align=1,
                   name="Separator_Flow_Caption"))
    w.append(update(FLOW_SEP, bx, by, bw, bh, 10, True, prec=0, units=False,
                    bg=WHITE, fg=(0, 0, 0), align=1, valign=1, name="Separator_Flow_Insert"))
    w.append(label("slm", x0 + 1, by + bh + 1, sw - 2, 11, 7, False, (0, 0, 0), align=1,
                   name="Separator_Flow_Unit"))
    # one column of value boxes in the markers' top-to-bottom order; the
    # magnet sensors' boxes are set off to the right of the fridge's
    # route each line's run across (top to bottom), then stack the value
    # boxes in the order of those runs, so the fan-out to the boxes never crosses
    taken, runs = [], {}
    for sensor in sorted(marks, key=lambda s: marks[s][1]):
        cx, cy = marks[sensor]
        others = [(ox - half, oy - half, ox + half, oy + half) for s, (ox, oy) in marks.items() if s != sensor]
        runs[sensor] = route(cx, round(cy), ELBOW, [], boxes, taken, others)
    tops, last = {}, None
    for sensor in sorted(runs, key=lambda s: (runs[s][-1][1], marks[s][1])):
        y_run = runs[sensor][-1][1]
        top = y_run - 10 if last is None else max(y_run - 10, last + READOUT_GAP)
        tops[sensor] = last = top
    for sensor, (cx, cy) in marks.items():
        rgb = FRIDGE_T.get(sensor) or MAGNET_T[sensor]
        top = tops[sensor]
        col = M_COLUMN if sensor.startswith("M") else F_COLUMN
        # every line fans out between the elbow and the fridge column; the
        # magnet sensors' then run on along their own row to their column
        ends = [(F_COLUMN - 2, top + 10)] + ([(col - 2, top + 10)] if col != F_COLUMN else [])
        w.append(label(sensor, col, top, 20, 20, 9, True, TEXT))
        # every thermometer's number 12 pt, centred both ways in its box
        # (Elena Long, 2026-12-09)
        w.append(update(thermometer_pv(sensor), col + 20, top, 50, 20, 12, True, prec=1,
                        bg=rgb, fg=ink(rgb), align=1, valign=1, name=f"Insert_{sensor}"))
        w.append(leader(runs[sensor] + ends, name=f"Leader_{sensor}"))
        w.append(rect(round(cx - half), round(cy - half), MARKER, MARKER, rgb, (30, 30, 30),
                      name=f"Marker_{sensor}"))
    return w


#: liquid helium fills (Elena Long, 2026-11-04): the magnet's below its
#: measured level, the fridge's below its covered thermometers; behind every
#: other detail of the drawing
MAGNET_LHE_FILL = (110, 165, 228)
FRIDGE_LHE_FILL = (135, 195, 240)
#: the fridge thermometers that can sit in the liquid, and the closeness to the
#: vapour-pressure temperature that means covered (Ells's level rule)
FRIDGE_BATH = ("F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "T1", "T3")
COVERED_K = 0.1


def lhe_fill(axis_x, lo_in, hi_in, half, name):
    """The magnet LHe below its level within one part of the space (lo_in-hi_in
    on the depth scale, half-width ``half``): full above hi_in, up to the level
    between, hidden below lo_in.  y and height follow Magnet_LI by rules, in
    screen coordinates like lhe_line."""
    a_screen = INSERT_DST[1] + (LEVEL_Y0 - INSERT_SRC[1]) * INSERT_SCALE
    b_screen = PX_PER_INCH * INSERT_SCALE
    top_full = a_screen - b_screen * hi_in
    bottom = a_screen - b_screen * lo_in + (2 * INSERT_SCALE if lo_in == 0 else 0)
    xml = rect(axis_x - half, level_y(hi_in), 2 * half, level_y(lo_in) - level_y(hi_in) + (2 if lo_in == 0 else 0),
               MAGNET_LHE_FILL, name=name, tooltip="Magnet LHe (AMI 135 level)")
    rules = (f'<rules><rule name="LHe top" prop_id="y" out_exp="true">'
             f'<exp bool_exp="pv0 &gt;= {hi_in}"><expression>{top_full:.3f}</expression></exp>'
             f'<exp bool_exp="true"><expression>{a_screen:.3f} - {b_screen:.4f}*pv0</expression></exp>'
             f"<pv_name>ca://{MAGNET_LEVEL}</pv_name></rule>"
             f'<rule name="LHe depth" prop_id="height" out_exp="true">'
             f'<exp bool_exp="pv0 &gt;= {hi_in}"><expression>{bottom - top_full:.3f}</expression></exp>'
             f'<exp bool_exp="true"><expression>{bottom - a_screen:.3f} + {b_screen:.4f}*pv0</expression></exp>'
             f"<pv_name>ca://{MAGNET_LEVEL}</pv_name></rule>"
             f'<rule name="LHe shown" prop_id="visible" out_exp="false">'
             f'<exp bool_exp="pv0 &gt; {lo_in} &amp;&amp; pv0 &lt;= 60"><value>true</value></exp>'
             f"<pv_name>ca://{MAGNET_LEVEL}</pv_name></rule></rules>")
    return xml.replace("</widget>", f"<visible>false</visible>{rules}</widget>")


#: Where the vapour-pressure temperature switches gauges: Manometer-Hi above,
#: Manometer-Lo below, as the old DAQ did.  Must equal
#: genesis_common.its90_helium.SWITCH_TORR (tests/test_vapor_pressure_choice.py).
VAPOR_SWITCH_TORR = 5.0

#: the vapour-pressure PVs every script that uses the temperature reads, in order
VAPOR_PVS = (f"{CRYO}:CELL:Cell_PI", f"{CRYO}:CELL:Cell_VapT", f"{CRYO}:VAC:LOW:Mano_VapT")

#: its90_helium.choose_vapor, in the Jython the Phoebus scripts run (they
#: cannot import Genesis).  tests/test_vapor_pressure_choice.py runs this text
#: against choose_vapor so the two can't drift apart.
VAPOR_RULE_PY = """
# Which gauge gives the vapour-pressure temperature (Ells, 2026-12-08):
# Manometer-Hi above SWITCH Torr, as the old DAQ did, Manometer-Lo below;
# if that gauge has no temperature, the other one; else none.
def _finite(v):
    return v is not None and not math.isnan(v) and not math.isinf(v)
def choose_vapor(hi_torr, hi_kelvin, lo_kelvin):
    if _finite(hi_torr) and hi_torr > SWITCH:
        order = (("Hi", hi_kelvin), ("Lo", lo_kelvin))
    else:
        order = (("Lo", lo_kelvin), ("Hi", hi_kelvin))
    for source, kelvin in order:
        if _finite(kelvin):
            return kelvin, source
    return float("nan"), ""
def read_double(pv):
    try:
        return PVUtil.getDouble(pv)
    except Exception:
        return float("nan")
""".replace("SWITCH", repr(VAPOR_SWITCH_TORR))

VAPOR_READOUT_SCRIPT = """from org.csstudio.display.builder.runtime.script import PVUtil
import math
RULE
kelvin, source = choose_vapor(read_double(pvs[0]), read_double(pvs[1]), read_double(pvs[2]))
if source:
    widget.setPropertyValue("text", "%.3f K (%s)" % (kelvin, source))
else:
    widget.setPropertyValue("text", "no reading")
""".replace("RULE", VAPOR_RULE_PY)


def scripted(xml, script, pvs, check_connections=False):
    """Attach an embedded script to a widget.  check_connections=False runs it
    even while one of its PVs is disconnected (each read is guarded), so one
    absent gauge doesn't blank a reading another gauge can give."""
    from xml.sax.saxutils import escape as esc
    check = '' if check_connections else ' check_connections="false"'
    names = "".join(f'<pv_name trigger="true">ca://{pv}</pv_name>' for pv in pvs)
    return xml.replace("</widget>", f'<scripts><script file="EmbeddedPy"{check}>'
                                    f"<text>{esc(script)}</text>{names}</script></scripts></widget>")


def vapor_readout(caption, x, y, w):
    """The vapour-pressure temperature, from whichever manometer is in range
    (its90_helium.choose_vapor), with the gauge it came from: "2.446 K (Hi)"."""
    tip = (f"He-4 vapour-pressure temperature (ITS-90). From Manometer-Hi above "
           f"{VAPOR_SWITCH_TORR:g} Torr and Manometer-Lo below, as the old DAQ did; "
           "if that gauge has no reading, from the other one.")
    value = label("no reading", x, y + 13, w, 20, 10, True, VAPOR_RGB, WHITE, tooltip=tip,
                  name="VaporTemp_Value")      # in its trace's colour (Ells, 2026-12-21)
    return label(caption, x, y, w, 13, 9, False, MUTED) + scripted(value, VAPOR_READOUT_SCRIPT, VAPOR_PVS)


FRIDGE_FILL_SCRIPT = """from org.csstudio.display.builder.runtime.script import PVUtil, ScriptUtil
import math
# Elena Long (2026-11-04): the fridge LHe fill reaches the highest covered
# thermometer -- one within COVERED of the vapour-pressure temperature
# (Manometer-Hi or -Lo, pvs 0-2: choose_vapor), or, with neither, of the
# coldest bath reading
names = NAMES
ys = YS
temps = []
for i in range(len(names)):
    try:
        temps.append(PVUtil.getDouble(pvs[i + 3]))
    except Exception:
        temps.append(float("nan"))
good = [t for t in temps if not math.isnan(t) and 0.5 < t < 5.5]
ref = choose_vapor(read_double(pvs[0]), read_double(pvs[1]), read_double(pvs[2]))[0]
if math.isnan(ref) or not 0.5 < ref < 5.5:
    ref = min(good) if good else float("nan")
covered = [ys[i] for i in range(len(names))
           if not math.isnan(temps[i]) and not math.isnan(ref) and abs(temps[i] - ref) <= COVERED]
nose = ScriptUtil.findWidgetByName(widget, "Fridge_LHe_Fill_Nose")
if covered:
    top = min(covered) - MARGIN
    can_top = max(top, CAN_TOP)
    widget.setPropertyValue("y", int(can_top))
    widget.setPropertyValue("height", int(max(CAN_BOTTOM - can_top, 0)))
    widget.setPropertyValue("visible", top < CAN_BOTTOM)
    if nose is not None:
        nose_top = max(top, NOSE_TOP)
        nose.setPropertyValue("y", int(nose_top))
        nose.setPropertyValue("height", int(max(NOSE_BOTTOM - nose_top, 0)))
        nose.setPropertyValue("visible", True)
else:
    widget.setPropertyValue("visible", False)
    if nose is not None:
        nose.setPropertyValue("visible", False)
"""


def fridge_fill(can_box, nose_box, marks):
    """The fridge LHe fill (can and nose), set by a script from the thermometers."""
    from xml.sax.saxutils import escape as esc
    names = [s for s in FRIDGE_BATH if s in marks]
    ys = [int(round(marks[s][1])) for s in names]
    script = (FRIDGE_FILL_SCRIPT.replace("NAMES", repr(names)).replace("YS", repr(ys))
              .replace("COVERED", repr(COVERED_K)).replace("MARGIN", "6")
              .replace("CAN_TOP", str(int(can_box[1]))).replace("CAN_BOTTOM", str(int(can_box[3])))
              .replace("NOSE_TOP", str(int(nose_box[1]))).replace("NOSE_BOTTOM", str(int(nose_box[3]))))
    # the rule goes in after the substitutions above, so they can't touch it
    script = script.replace("import math\n", "import math\n" + VAPOR_RULE_PY, 1)
    pvs = [f'<pv_name trigger="true">ca://{pv}</pv_name>' for pv in VAPOR_PVS]
    pvs += [f'<pv_name trigger="true">ca://{thermometer_pv(s)}</pv_name>' for s in names]
    # runs with a gauge or thermometer disconnected: every read is guarded
    scripts = (f'<scripts><script file="EmbeddedPy" check_connections="false"><text>{esc(script)}</text>'
               f'{"".join(pvs)}</script></scripts>')
    can = rect(int(can_box[0]) + 1, int(can_box[1]) + 1, int(can_box[2] - can_box[0]) - 2,
               int(can_box[3] - can_box[1]) - 2, FRIDGE_LHE_FILL, name="Fridge_LHe_Fill",
               tooltip="Fridge LHe: up to the highest thermometer reading the vapour-pressure temperature")
    nose = rect(int(nose_box[0]) + 1, int(nose_box[1]), int(nose_box[2] - nose_box[0]) - 2,
                int(nose_box[3] - nose_box[1]) - 1, FRIDGE_LHE_FILL, name="Fridge_LHe_Fill_Nose")
    can = can.replace("</widget>", f"<visible>false</visible>{scripts}</widget>")
    nose = nose.replace("</widget>", "<visible>false</visible></widget>")
    return can, nose


def lhe_line(axis_x):
    """The magnet LHe surface: a line across the LHe space at the measured
    level.  Its screen y follows Magnet_LI by a rule (y = A - B * inches, the
    depth scale mapped to the screen); hidden outside 0-31 in or without a
    reading."""
    a_screen = INSERT_DST[1] + (LEVEL_Y0 - INSERT_SRC[1]) * INSERT_SCALE
    b_screen = PX_PER_INCH * INSERT_SCALE
    xml = rect(axis_x - BELLY_HALF, level_y(0), 2 * BELLY_HALF, 3, LHE_BLUE, name="Magnet_LHe_Level",
               tooltip="Magnet LHe level (AMI 135), at its height on the depth scale")
    rules = (f'<rules><rule name="LHe height" prop_id="y" out_exp="true">'
             f'<exp bool_exp="true"><expression>{a_screen:.3f} - {b_screen:.4f}*pv0</expression></exp>'
             f"<pv_name>ca://{MAGNET_LEVEL}</pv_name></rule>"
             f'<rule name="LHe shown" prop_id="visible" out_exp="false">'
             f'<exp bool_exp="pv0 &gt;= 0 &amp;&amp; pv0 &lt;= 31"><value>true</value></exp>'
             f"<pv_name>ca://{MAGNET_LEVEL}</pv_name></rule></rules>")
    return xml.replace("</widget>", f"<visible>false</visible>{rules}</widget>")


def _insert_drawing():
    """The insert, magnet space and depth scale in drawing coordinates."""
    w = []
    # magnet LHe space: bore, belly, neck (one outline), and its depth scale
    belly_top, support_y, bottom = level_y(NECK_IN), level_y(BELLY_IN[0]), level_y(0) + 2
    a, b, n = AXIS_X, belly_top, level_y(NECK_TOP_IN)
    # the dewar's outer wall, light, around the whole LHe space
    w.append(rect(a - BELLY_HALF - 6, n, 2 * BELLY_HALF + 12, bottom + 6 - n, DEWAR, (150, 170, 200),
                  name="Magnet_Dewar_Outer", transparent=True))
    w.append(polygon([(a - NECK_HALF, n), (a - NECK_HALF, b), (a - BELLY_HALF, b), (a - BELLY_HALF, support_y),
                      (a - BORE_HALF, support_y), (a - BORE_HALF, bottom), (a + BORE_HALF, bottom),
                      (a + BORE_HALF, support_y), (a + BELLY_HALF, support_y), (a + BELLY_HALF, b),
                      (a + NECK_HALF, b), (a + NECK_HALF, n)], DEWAR, NAVY, 2, name="Magnet_LHe_Space"))
    # the liquid below the level, behind everything else (Elena Long, 2026-11-04)
    w.append(lhe_fill(a, 0.0, BELLY_IN[0], BORE_HALF, "Magnet_LHe_Fill_Bore"))
    w.append(lhe_fill(a, BELLY_IN[0], NECK_IN, BELLY_HALF, "Magnet_LHe_Fill_Belly"))
    for inch in range(0, 31, 5):
        yy = level_y(inch)
        w.append(rect(762, yy, 10, 1, NAVY))
        if inch != 20:
            w.append(label(str(inch), 740, yy - 6, 20, 12, 8, False, NAVY, align=2))
    w.append(label("LHe (in)", 722, 420, 44, 14, 8, True, LHE_BLUE, align=2))
    w.append(update(MAGNET_LEVEL, 722, 434, 44, 16, 8, True, fmt=1, prec=1, units=False,
                    fg=LHE_BLUE, align=2, name="Magnet_LHe_Reading"))
    w.append(lhe_line(a))
    alarm_y = level_y(20)
    top_y = support_y
    # solenoid (the nose fits in its bore), from 0.9" to just under the 16.5" support baffle
    s_top, s_bot = level_y(SOLENOID_IN[1]), level_y(SOLENOID_IN[0])
    wall = SOLENOID_OD_HALF - SOLENOID_ID_HALF
    w.append(rect(a - SOLENOID_OD_HALF, s_top, wall, s_bot - s_top, COIL, COIL_LINE, name="Coil_L"))
    w.append(rect(a + SOLENOID_ID_HALF, s_top, wall, s_bot - s_top, COIL, COIL_LINE, name="Coil_R"))
    # insert head, above the dewar: feedthroughs, top plate, pump-out line;
    # the HX flange (the lower dark bar) sits on the dewar's top flange
    for fx in (846, 866, 934, 954):
        w.append(rect(fx, 180, 6, 36, (120, 126, 136)))
    w.append(rect(996, 176, 16, 130, STEEL, name="Shape_PumpOut_Riser"))
    w.append(label("pump-out", 950, 176, 46, 12, 8, False, MUTED))
    w.append(rect(820, 216, 160, 12, STEEL, name="Shape_Head_Plate"))
    w.append(rect(828, 228, 144, 170, INSERT, MUTED, name="Shape_Upper_Insert"))
    w.append(rect(972, 290, 40, 16, STEEL, name="Shape_PumpOut_Line"))
    w.append(rect(812, 398, 176, FLANGE_Y - 398, STEEL, name="Shape_Flange"))
    # fridge column: can, liquid, central tube, the two heat-exchanger stacks
    # (copper tubing staggered between the upper plates), and the separator
    w.append(rect(846, 408, 108, 424, INSERT, MUTED, name="Shape_Fridge_Can"))
    n, y0, pitch = LOWER_HX
    w.append(rect(AXIS_X - PUMP_TUBE_W // 2, 228, PUMP_TUBE_W, 604, STEEL, name="Shape_Pumping_Tube"))
    n, y0, pitch = UPPER_HX
    for i in range(n - 1):
        for tx in ((864, 898, 932) if i % 2 == 0 else (881, 915)):
            w.append(rect(tx, y0 + i * pitch + 4, 3, pitch - 4, COPPER, name=f"Coil_Tube_{i}_{tx}"))
    for stack, (n, y0, pitch) in (("U", UPPER_HX), ("L", LOWER_HX)):
        for i in range(n):
            pw = UPPER_PLATE_W if stack == "U" else (MIDDLE_PLATE_W if i < N_MIDDLE else LOWER_PLATE_W)
            w.append(rect(AXIS_X - pw // 2, y0 + i * pitch, pw, 4 if stack == "U" else 3, BAFFLE,
                          name=f"Baffle_{stack}{i + 1}"))
    sx, sy, sw, sh = SEPARATOR
    w.append(rect(sx, sy, sw, sh, (165, 171, 181), (70, 76, 86), 2, corner=6, name="Shape_Separator"))
    # magnet-space baffles: 5 in the neck (ring from the wall to the insert),
    # and the magnet-support baffle at 16.5"
    for i, by in enumerate(neck_baffle_ys()):
        inner = 72 if by < 398 else 54          # upper insert above the HX flange, fridge can below
        w.append(rect(a - NECK_HALF + 2, by - 3, NECK_HALF - inner - 2, 3, STEEL,
                      name=f"Magnet_Baffle_N{i + 1}_L"))
        w.append(rect(a + inner, by - 3, NECK_HALF - inner - 2, 3, STEEL, name=f"Magnet_Baffle_N{i + 1}"))
    # the support baffle is the same ring as the neck baffles
    w.append(rect(a - NECK_HALF + 2, support_y - 6, NECK_HALF - 56, 5, STEEL, name="Magnet_Baffle_Support_L"))
    w.append(rect(a + 54, support_y - 6, NECK_HALF - 56, 5, STEEL, name="Magnet_Baffle_Support"))
    # nose (tail) and target cup
    w.append(rect(873, 832, 54, 214, INSERT, MUTED, name="Shape_Nose"))
    # the target cup is not drawn (Elena Long, 2026-10-24); this invisible box
    # keeps its position, where T1 / T3 sit at the magnet centre
    w.append(rect(879, 900, 42, 140, None, name="Target_Cup", transparent=True))
    # the alarm and magnet-top lines go over the coils
    w.append(rect(a - BELLY_HALF, alarm_y, 2 * BELLY_HALF, 2, ALARM, name="Level_Alarm_Line"))
    w.append(label('20" alarm', 726, alarm_y - 6, 46, 12, 8, True, ALARM))
    w.append(dashed(a - BELLY_HALF, top_y, 2 * BELLY_HALF, REFERENCE, name="Magnet_Top_Line"))
    w.append(label('16.5"', 726, top_y - 6, 46, 12, 8, True, REFERENCE))
    return w


#: the polarization history, its colours named in its title (Elena Long,
#: 2026-12-21: Okabe-Ito colours, for a red/green colour-blind eye; P area was
#: green, P fit grey, Q fit magenta.  A grey P fit and a purple Q fit look
#: alike to a deuteranope, so P fit is black now.)
POLARIZATION_TITLE = "P area (blue), P fit (black), Q fit (purple), Q eq (orange)"
POLARIZATION_TRACES = [("P area", "P_AREA", OKABE_ITO["blue"], 0),
                       ("P fit", "P_FIT", OKABE_ITO["black"], 0),
                       ("Q fit", "Q_FIT", OKABE_ITO["reddish purple"], 0),
                       ("Q eq", "Q_EQ", OKABE_ITO["orange"], 0)]
#: P area's headline box, a tint of its trace's blue (was a light green)
P_AREA_TINT = (214, 232, 243)
#: the processed NMR signal, blue as on the NMR fitter screen (was red)
NMR_RGB = OKABE_ITO["blue"]


def nmr():
    x, y = 1002, 48
    w = [card("NMR", x, y, 640, 520, "NMR")]
    for i, (cap, pv) in enumerate((("Fitter", "FITTER_UP"), ("Publisher", "PUBLISHER_CONNECTED"),
                                   ("Calibrated", "CALIBRATED"))):
        # off is a fault, as on the NMR fitter screen (Elena Long, 2026-12-21)
        w.append(led(f"{FIT}:{pv}", 1012 + i * 100, 82, 16, off=ALARM))
        w.append(label(cap, 1032 + i * 100, 80, 76, 20, 10))
    w.append(label("Mode", 1316, 80, 40, 20, 10, False, MUTED))
    w.append(update(f"{FIT}:MODE_RBV", 1356, 80, 180, 20, 10, True))
    # the polarization numbers in a column on the left, P area (the DAQ's
    # "Polarization", the area method) as the headline
    cx, cw = 1010, 130
    w.append(label("Polarization (area)", cx, 106, cw, 14, 9, True, MUTED))
    w.append(update(f"{FIT}:P_AREA", cx, 120, 108, 38, 20, True, prec=2, units=False, bg=P_AREA_TINT,
                    align=2, name="NMR_P"))
    w.append(label("%", cx + 110, 120, 20, 38, 16, True))
    for i, (cap, pv) in enumerate((("P (fit)", "P_FIT"), ("Q (fit)", "Q_FIT"), ("Q (equilibrium)", "Q_EQ"))):
        yy = 170 + i * 50
        w.append(label(cap, cx, yy, cw, 14, 9, True, MUTED))
        w.append(update(f"{FIT}:{pv}", cx, yy + 14, 108, 30, 14, True, prec=2, units=False, align=2))
        w.append(label("%", cx + 110, yy + 14, 20, 30, 12, True))
    w.append(field("red. chi2", f"{FIT}:RED_CHISQ", cx, 324, cw, 10, prec=3))
    w.append(field("Last fit", f"{FIT}:LAST_TS", cx, 364, cw, 9))
    # the plot's sweep average, bottom left (Elena Long, 2026-12-09): the
    # button, the number of sweeps, and a bar filling until the average holds
    # them all; turning it off empties the average.  This screen's view only:
    # no PV is written, and the fits and other screens keep single sweeps.
    w.append(label("Plot average (sweeps)", cx, 498, cw, 14, 9, True, MUTED))
    w.append(toggle("Average", AVG_ON, cx, 514, 78, 28, "NMR_Average",
                    "Show the running average of the last N sweeps in this NMR plot. "
                    "This view only: no PV is written and the fits use single sweeps. "
                    "Off empties the average."))
    w.append(entry(AVG_N, cx + 82, 514, cw - 82, 28, "NMR_Average_N",
                   f"Number of sweeps in the average (1-{AVG_MAX_SWEEPS})"))
    w.append(progress(AVG_FILL, cx, 546, cw, 14, "NMR_Average_Fill", NAVY,
                      "Sweeps in the average so far, out of the number asked for"))
    # the processed NMR signal above the polarization history, right of the column
    px, pw = 1146, 490
    w.append(nmr_plot(px, 104, pw, 230))
    w.append(history_plot("Polarization", POLARIZATION_TITLE, px, 338, pw, 226, "POL",
                          POLARIZATION_TRACES, [("%", False, -60, 60)], 180))
    return w


def holeburning():
    x, y = 1646, 48
    w = [card("Holeburning (ssRF)", x, y, 250, 520, "Holeburning")]
    rows = (("HB frequency", f"{SSRF}:GEN:FREQ_RBV", 4), ("HB level", f"{SSRF}:GEN:LEVEL_RBV", 2),
            ("Generator RF", f"{SSRF}:GEN:RF_RBV", None), ("FM", f"{SSRF}:GEN:FM_RBV", None),
            ("Power sweep armed", f"{SSRF}:GEN:SWEEP_ARM_RBV", None),
            ("WaveGen output", f"{SSRF}:WGEN:OUTPUT_RBV", None),
            ("NMR switch", f"{SSRF}:NMR_SW:STATE_RBV", None), ("HB (RF) switch", f"{SSRF}:RF_SW:STATE_RBV", None),
            ("Interlock", f"{SSRF}:ILK:STATE", None), ("Interlock reason", f"{SSRF}:ILK:REASON", None),
            ("Sequencer", f"{SSRF}:SEQ:STATE", None), ("Generator comm", f"{SSRF}:GEN:COMM", None))
    for i, (cap, pv, prec) in enumerate(rows):
        w.append(field(cap, pv, 1654, 76 + i * 36, 234, 10, prec=prec))
    w.append(open_button("ssRF screen", "genesis_ssrf.bob", 1654, 512, 115, 26))
    w.append(open_button("NMR fitter", "genesis_ssrf_fitter.bob", 1773, 512, 115, 26))
    w.append(label("Burns are run from the ssRF screen.", 1654, 540, 234, 22, 9, False, MUTED))
    return w


#: the right-hand column's two rows of cards (Ells, 2026-12-16): the upper
#: cards (Superconducting Magnet, Microwaves) lost their third row (the Fringe
#: field screen button; SIG and the Magic +/- placeholder), and the lower ones
#: (EPR, Slowsweep) took the height, for a taller SIG plot
UPPER_Y, UPPER_H = 572, 114
LOWER_Y = UPPER_Y + UPPER_H + 4
LOWER_H = 911 - LOWER_Y


def sc_magnet():
    x, y = 1002, UPPER_Y
    w = [card("Superconducting Magnet", x, y, 445, UPPER_H, "SCMagnet", ("Magnet", "genesis_magnet.bob"))]
    # the IPS120-10 supply (magnet_ioc): the magnet's own current (the supply's
    # while driven, the persistent current while persistent) and the field from
    # the NMR-measured equation
    w.append(field("Magnet current (A)", f"{MAG}:MAGNET_CURRENT", 1010, 602, 140, 11, prec=4))
    w.append(field("Field (T)", f"{MAG}:FIELD", 1156, 602, 140, 11, prec=5))
    w.append(field("NMR freq. from field (MHz)", f"{MAG}:NMR_D", 1302, 602, 140, 11, prec=4))
    w.append(field("Switch heater", f"{MAG}:HEATER", 1010, 642, 140, 9))
    # scientific notation, 4 significant figures (Elena Long, 2026-10-24)
    w.append(field("Fringe field (LS455)", f"{CRYO}:FIELD:Fringe_FieldT", 1156, 642, 140, 11, prec=3, fmt=2))
    w.append(field("Gaussmeter reading", f"{CRYO}:FIELD:Fringe_Field", 1302, 642, 90, 11, prec=3, fmt=2))
    w.append(update(f"{CRYO}:FIELD:Fringe_Unit", 1394, 657, 48, 21, 10))
    # no Fringe field screen button (Ells, 2026-12-16): the Magnet screen,
    # from this card's header, has the fringe field and its calibration plot
    return w


def microwaves():
    x, y = 1451, UPPER_Y
    w = [card("Microwaves", x, y, 445, UPPER_H, "Microwaves", ("Microwave screen", "genesis_microwave.bob"))]
    w.append(field("Output frequency", f"{MW}:SUP:OutputFrequencyRBV", 1459, 602, 140, 11, prec=4))
    w.append(field("Source power", f"{MW}:SRC:MW_PWRI", 1605, 602, 140, 11, prec=1))
    w.append(field("UCA voltage", f"{MW}:PS:VMEAS", 1751, 602, 140, 11, prec=3))
    # Ells (2026-12-16): each setpoint under its reading, the frequency under
    # the output frequency, the UCA voltage under the UCA voltage, in place of
    # the UCA output indicator (on the Microwave screen's UCA card); RF state
    # and RF permissive share the middle column, half each.
    w.append(label("Frequency SP (GHz)", 1459, 642, 140, 15, 9, False, MUTED))
    w.append(frequency_setpoint_entry(1459, 657, 140, 21, "MW_Freq_CMD"))
    w.append(label("RF state", 1605, 642, 68, 15, 9, False, MUTED))
    w.append(led(f"{MW}:SUP:RFActual", 1605, 660, 16, valid_pv=f"{MW}:SUP:RFValid"))
    w.append(update(f"{MW}:SUP:RFState", 1623, 657, 50, 21, 9, True))
    w.append(label("RF permissive", 1675, 642, 70, 15, 9, False, MUTED))
    # not permissive is an alarm, as on the Microwave screen (Elena Long, 2026-12-21)
    w.append(led(f"{MW}:SUP:RFPermissive", 1675, 660, 16, off=ALARM))
    w.append(update(f"{MW}:SUP:RFPermissive", 1693, 657, 52, 21, 9, True))
    w.append(label("UCA voltage SP (V)", 1751, 642, 140, 15, 9, False, MUTED))
    w.append(uca_setpoint_entry(1751, 657, 140, 21, "UCA_VSET_CMD"))
    # SIG's reading is beside its plot in the EPR card now, and Magic +/- are
    # on the Microwave screen, where they work (Ells, 2026-12-16)
    return w


#: SIG (the microwave power monitor) vs time, in the EPR card for now
SIG_TITLE = "SIG"
SIG_TRACES = [("SIG", "SIG_VI", OKABE_ITO["reddish purple"], 0)]     # Okabe-Ito (2026-12-21)
SIG_AXIS = ("V", False, 0, 10)


def epr():
    x, y = 1002, LOWER_Y
    w = [card("EPR", x, y, 445, LOWER_H, "EPR")]
    # Temporary (Ells, 2026-12-16): until the EPR is read, its plot box shows
    # SIG, the microwave power monitor, against time, with SIG's reading to its
    # right.  Put the EPR signal back here (placeholder_plot "EPRSignal", "EPR
    # signal vs field") when it is.
    w.append(history_plot("SIG", SIG_TITLE, 1010, y + 30, 280, LOWER_H - 38, "SIG", SIG_TRACES, [SIG_AXIS], 60))
    # the SIG scope's CH1 mean (optional IOC: genesisctl.sh mw-scope-start)
    w.append(field("SIG (V)", f"{MW}:SCOPE:SIG_VI", 1298, y + 30, 140, 11, prec=3))
    for i, (key, cap, what) in enumerate((("EPRLockIn", "Lock-in", "EPR lock-in amplifier"),
                                          ("EPRCoils", "EPR coils", "EPR sweep coils"),
                                          ("EPRFieldSweep", "Field sweep", "EPR field sweep"))):
        w.append(placeholder(key, cap, 1298, y + 30 + (i + 1) * 44, 140, what))
    return w


#: the Slowsweep card's settings: (key, caption, PV suffix, precision, tooltip)
SWEEP_SETTINGS = (
    ("Start", "Start (GHz)", "SweepStart", 5, "First frequency of the sweep (GHz)"),
    ("Stop", "Stop (GHz)", "SweepStop", 5, "Last frequency of the sweep (GHz)"),
    ("Step", "Step (GHz)", "SweepStep", 5, "Frequency step between points (GHz; 0.001 = 1 MHz)"),
    ("Dwell", "Dwell (s)", "SweepDwell", 1, "Time at each frequency, from when it is set (s)"),
)


def slowsweep():
    """The DAQ's slow sweep: the microwave supervisor's step-and-dwell sweep,
    with the same settings and Start / Stop as the Microwave screen (Ells,
    2026-12-16).  The supervisor refuses a sweep that leaves the frequency
    window or has no Vaunix; a sweep changes the frequency only, never RF."""
    x, y = 1451, LOWER_Y
    w = [card("Slowsweep", x, y, 445, LOWER_H, "Slowsweep")]
    for i, (key, cap, suffix, prec, tip) in enumerate(SWEEP_SETTINGS):
        sx = 1459 + i * 107
        w.append(label(cap, sx, y + 32, 100, 15, 9, False, MUTED))
        w.append(logic_entry(f"{MW}:SUP:{suffix}", sx, y + 47, 100, 26, f"Sweep_{key}", prec, tip))
    w.append(write_button("Start sweep", f"{MW}:SUP:SweepStartCommand", 1, 1459, y + 86, 150, 30, "Sweep_Start_Cmd",
                          "Start the slow sweep with the settings above (no pop-up, as on the Microwave screen)"))
    w.append(write_button("Stop sweep", f"{MW}:SUP:SweepStopCommand", 1, 1615, y + 86, 150, 30, "Sweep_Stop_Cmd",
                          "Stop the sweep; the frequency stays where it is"))
    w.append(update(f"{MW}:SUP:SweepState", 1771, y + 86, 117, 30, 11, True))
    w.append(inline("Progress", f"{MW}:SUP:SweepProgress", 1459, y + 130, 70, 110, prec=1))
    w.append(inline("Frequency", f"{MW}:SUP:SweepCurrentFrequency", 1645, y + 130, 75, 168, prec=5))
    w.append(inline("Error", f"{MW}:SUP:SweepError", 1459, y + 160, 70, 359))
    return w


def _display(name, width, height, widgets) -> str:
    body = "\n  ".join(widgets)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f"<!-- Generated by tools/make_panopticon.py: edit the generator, not this file. -->\n"
            f'<display version="2.0.0">\n'
            f"  <name>{escape(name)}</name>\n  <width>{width}</width>\n  <height>{height}</height>\n"
            f"  <background_color>{col(WHITE)}</background_color>\n  {body}\n</display>\n")


def large_view_note(view: str) -> str:
    """The note beside a large view's plot: its time axis and history."""
    _, _, group, _, _, span = LARGE_VIEWS[view]["plot"]
    unit = {"min": "minutes", "h": "hours"}[HIST_UNITS[group]]
    shown = "hour" if (span, HIST_UNITS[group]) == (60, "min") else f"{span} {HIST_UNITS[group]}"
    return (f"Time is in {unit} before now (0 = newest). The plot opens on the last {shown}, like the "
            f"Panopticon; the trend history keeps {HIST_KEEPS.get(group, HIST_KEEPS_DEFAULT)}. "
            "Zoom and pan with the plot's toolbar.")


def large_view_note_y(view: str) -> int:
    """Top of a large view's note: its usual place, or lower when the readings
    reach that far (each reading is 72 px from y 88 and ends 62 px down)."""
    v = LARGE_VIEWS[view]
    last_end = 88 + (len(v["plot"][3]) - 1) * 72 + 62
    return max(340 if "extra" in v else 392, last_end + 12)


def build_large(view: str) -> str:
    """A Fridge, Magnet or Shells Space plot full size, in its own tab
    (opened by its button in that card's header on the Panopticon).  The same traces, scale and window
    as the Panopticon's plot, with a legend, bigger fonts and each trace's
    reading now.  Read-only, like the Panopticon."""
    v = LARGE_VIEWS[view]
    key_, title, group, traces, axis, span = v["plot"]
    fmt, prec = v["fmt"]
    _n[0] = 0
    w = [rect(0, 0, LARGE_W, LARGE_H, WHITE, name="Page"),
         rect(0, 0, LARGE_W, 44, NAVY_DARK, name="Header"),
         label(v["title"], 14, 2, 600, 26, 18, True, WHITE, name="Title"),
         label(f"The Panopticon's {v['card']} Space {v['what']} plot, full size (read-only)", 15, 26, 900, 16, 9,
               False, WHITE),
         history_plot(key_, title, 10, 54, (PICTURE_X - 20) if view in PICTURE_VIEWS else 1090,
                      v.get("plot_h", LARGE_H - 64), group, traces, [axis], span,
                      font_size=12, title_size=14, line_width=3, legend=True),
         label("Now", 1112, 54, 278, 24, 14, True, NAVY)]
    for i, (name, k, rgb, _axis) in enumerate(traces):
        y = 88 + i * 72
        w.append(rect(1112, y + 3, 18, 18, rgb, name=f"Swatch_{k}"))
        # the name in dark text beside its colour swatch: some trace colours
        # are too light to read as text (Elena Long, 2026-12-21)
        w.append(label(f"{name} ({v['unit']})", 1136, y, 254, 24, 13, True, TEXT))
        w.append(update(v["now"][k], 1112, y + 26, 278, 36, 18, True, fmt=fmt, prec=prec, name=f"Now_{k}"))
    # below the last reading (Ells, 2026-12-16: with five, the Magnet thermometry
    # note sat on top of M5's)
    w.append(label(large_view_note(view), 1112, large_view_note_y(view), 278, 110, 11, False, MUTED,
                   wrap=True, valign=0))
    if "extra" in v:
        w.extend(v["extra"]())
    if view in PICTURE_VIEWS:
        w.append(insert_embed(PICTURE_X, PICTURE_Y, PICTURE_W))
    return _display(f"Genesis Panopticon - {v['title']}", LARGE_W, LARGE_H, w)


def build_pressures_large() -> str:
    return build_large("Pressures")


def build() -> str:
    _n[0] = 0
    w = [rect(0, 0, W, H, WHITE, name="Page")]
    for part in (header, magnet_space, fridge_space, shells_space, lab_space, insert_cartoon, nmr,
                 holeburning, sc_magnet, microwaves, epr, slowsweep):
        w.extend(part())
    return _display("Genesis Panopticon", W, H, w)


#: The insert picture alone (Ells, 2026-12-21): the drawing, its thermometer
#: markers, leader lines and coloured readout boxes, without the Target insert
#: card's header and selectors, for other screens to embed (the cryo Fridge
#: screen, beside its list of temperatures: tools/cryo_history_trends.py), so
#: a trace's colour can be matched to the sensor's place in the insert.
# not "panopticon" in the name: the cryo screens embed it, and they stand alone
INSERT_PICTURE = ROOT / "gui" / "genesis_insert_picture.bob"
#: the card and its four selector fields come first in insert_cartoon()
INSERT_HEADER_WIDGETS = 5
INSERT_MARGIN = 4
#: the empty strip at the top of the insert picture's display (see build_insert)
INSERT_TOP = 148


def build_insert() -> str:
    """The insert picture as its own display.  Its widgets move left by the
    picture's left edge, but keep their Panopticon y: the fridge fill script and
    the magnet level rules set absolute y positions (never x).  So the display
    starts with an empty strip INSERT_TOP high; screens that embed it lay a
    transparent embed over that strip (INSERT_TOP is exported for them).  (A
    group at a negative position, the first try, is not drawn by Phoebus 5.0.5
    inside an embedded display.)"""
    _n[0] = 0
    parts = insert_cartoon()[INSERT_HEADER_WIDGETS:]
    xs = [int(v) for s in parts for v in re.findall(r"<x>(-?\d+)</x>", s)]
    ys = [int(v) for s in parts for v in re.findall(r"<y>(-?\d+)</y>", s)]
    left = min(xs) - INSERT_MARGIN
    width = (618 + 380) - left                      # the Target insert card's right edge
    height = max(ys) + 30                           # the lowest readout box and its 20 px
    moved = [re.sub(r"<x>(-?\d+)</x>", lambda m: f"<x>{int(m.group(1)) - left}</x>", s) for s in parts]
    return _display("Genesis insert picture", width, height,
                    [rect(0, INSERT_TOP, width, height - INSERT_TOP, CARD, name="Page")] + moved)


def insert_embed(x, y, w, name="Insert_Picture") -> str:
    """An embedded insert picture (INSERT_PICTURE) whose drawing fills a box w
    wide with its top at y; the embed reaches up over the display's empty top
    strip (INSERT_TOP) and is transparent there.  y must be at least
    INSERT_TOP * w / width so the embed does not start above the screen."""
    saved = _n[0]
    text = build_insert()
    _n[0] = saved
    dw, dh = (int(v) for v in re.search(r"<width>(\d+)</width>\s*<height>(\d+)</height>", text).groups())
    scale = w / dw
    top = y - round(INSERT_TOP * scale)
    if top < 0:
        raise ValueError(f"insert picture at y={y} would start above the screen ({top})")
    return (f'<widget type="embedded" version="2.0.0"><name>{name}</name>'
            f"<file>{INSERT_PICTURE.name}</file><x>{x}</x><y>{top}</y><width>{w}</width>"
            f"<height>{round(dh * scale)}</height><resize>1</resize><transparent>true</transparent>"
            f"<tooltip>Where each thermometer sits: its box has its trace's colour</tooltip></widget>")


#: the large views that show the insert picture between the plot and the
#: readings (Ells, 2026-12-21: "the same system viewer" as the Fridge screen)
PICTURE_VIEWS = ("Level", "Thermometry", "Pressures", "Flows")
# the drawing starts at y 166 so the embed's empty top strip clears the header
PICTURE_X, PICTURE_Y, PICTURE_W = 800, 166, 300


def main():
    outputs = ([(OUT, build())] + [(v["path"], build_large(k)) for k, v in LARGE_VIEWS.items()]
               + [(INSERT_PICTURE, build_insert())])
    for path, text in outputs:
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
