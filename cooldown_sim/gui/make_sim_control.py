#!/usr/bin/env python3
"""Generate cooldown_sim/gui/genesis_sim_control.bob (the Sim Control screen).

Run:  python -m cooldown_sim.gui.make_sim_control

The screen lives in cooldown_sim/gui/, not gui/: the live operator screens
directory is scanned by live regression tests, and nothing sim-specific may
appear among the live displays.  It opens the unchanged live screens through
relative links.
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from cooldown_sim.sim_pvs import AUTOPILOT_LEGS, FAULT_INSTRUMENTS

OUT = Path(__file__).with_name("genesis_sim_control.bob")
P = "UNH:GEN:SIM"
W, H = 1400, 1190

NAVY = (0, 53, 145)
# Colour-blind safe (Elena Long, 2026-12-21), as on the live screens
# (tools/make_panopticon.py): the banner and the fitter's trace the alarm
# vermillion, the truth the Okabe-Ito blue; LEDs on the OK blue-green, off
# grey; the go / caution / stop buttons pale tints of OK, warning and alarm.
# Red against green is what a red/green colour-blind eye cannot tell apart.
RED = (213, 94, 0)
BLUE = (0, 114, 178)
STATUS_OK = (0, 158, 115)
OFF = (190, 190, 190)
GO_TINT = (191, 231, 220)
CAUTION_TINT = (250, 230, 200)
STOP_TINT = (246, 214, 191)
CARD = (245, 248, 252)
CARD_HEADER = (220, 231, 243)
WHITE = (255, 255, 255)
TEXT = (28, 38, 48)
MUTED = (85, 96, 108)


def col(rgb):
    r, g, b = rgb
    return f'<color red="{r}" green="{g}" blue="{b}" alpha="255"/>'


def font(size, bold=False):
    return (f'<font><font family="Liberation Sans" style="{"BOLD" if bold else "REGULAR"}" '
            f'size="{size}.0"/></font>')


_n = [0]


def _name(prefix):
    _n[0] += 1
    return f"{prefix}{_n[0]}"


def rect(x, y, w, h, bg, line=None):
    border = f"<line_width>1</line_width><line_color>{col(line)}</line_color>" if line else \
        "<line_width>0</line_width>"
    return (f'<widget type="rectangle" version="2.0.0"><name>{_name("Rect")}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>{border}"
            f"<background_color>{col(bg)}</background_color></widget>")


def label(text, x, y, w, h, size=11, bold=False, fg=TEXT, bg=None, align=0):
    back = f"<background_color>{col(bg)}</background_color><transparent>false</transparent>" if bg else ""
    return (f'<widget type="label" version="2.0.0"><name>{_name("Label")}</name>'
            f"<text>{escape(text)}</text><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(size, bold)}<foreground_color>{col(fg)}</foreground_color>{back}"
            f"<horizontal_alignment>{align}</horizontal_alignment>"
            f"<vertical_alignment>1</vertical_alignment></widget>")


#: char-waveform (longString) PVs must be shown with format STRING (6)
LONG_STRINGS = ("WINDOW", "LAST_EVENT", "RUN_DIR", "NOTE_RBV", "NOTE_CMD", "WORLD_HINT")


def update(pv, x, y, w, h, size=11, bold=False, fmt=None, prec=None, units=True):
    if fmt is None and pv.rsplit(":", 1)[-1] in LONG_STRINGS:
        fmt = 6
    extra = f"<format>{fmt}</format>" if fmt is not None else ""
    extra += f"<precision>{prec}</precision>" if prec is not None else ""
    extra += "" if units else "<show_units>false</show_units>"
    return (f'<widget type="textupdate" version="2.0.0"><name>{_name("Upd")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"{font(size, bold)}<background_color>{col(WHITE)}</background_color>"
            f"<foreground_color>{col(TEXT)}</foreground_color>{extra}</widget>")


def led(pv, x, y, size=20):
    """On the OK blue-green, off grey: never Phoebus's default dark-green off."""
    return (f'<widget type="led" version="2.0.0"><name>{_name("Led")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{size}</width>"
            f"<height>{size}</height><off_color>{col(OFF)}</off_color><on_color>{col(STATUS_OK)}</on_color>"
            f"</widget>")


def button(text, pv, value, x, y, w=90, h=30, confirm=None, bg=None):
    conf = (f"<show_confirm_dialog>true</show_confirm_dialog><confirm_message>{escape(confirm)}</confirm_message>"
            if confirm else "")
    back = f"<background_color>{col(bg)}</background_color>" if bg else ""
    return (f'<widget type="action_button" version="3.0.0"><name>{_name("Btn")}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f'<actions><action type="write_pv"><pv_name>ca://{pv}</pv_name><value>{escape(str(value))}</value>'
            f"<description>{escape(text)}</description></action></actions>"
            f"<text>{escape(text)}</text>{back}{conf}</widget>")


def open_button(text, path, x, y, w=170, h=30):
    return (f'<widget type="action_button" version="3.0.0"><name>{_name("Open")}</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f'<actions><action type="open_display"><file>{escape(path)}</file><target>tab</target>'
            f"<description>{escape(text)}</description></action></actions>"
            f"<text>{escape(text)}</text></widget>")


def entry(pv, x, y, w, h=28, tooltip=""):
    fmt = "<format>6</format>" if pv.rsplit(":", 1)[-1] in LONG_STRINGS else ""
    return (f'<widget type="textentry" version="3.0.0"><name>{_name("Entry")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<tooltip>{escape(tooltip)}</tooltip><background_color>{col(WHITE)}</background_color>"
            f"<border_alarm_sensitive>false</border_alarm_sensitive>{fmt}</widget>")


def combo(pv, x, y, w, h=26):
    return (f'<widget type="combo" version="2.0.0"><name>{_name("Combo")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<items_from_pv>true</items_from_pv><border_alarm_sensitive>false</border_alarm_sensitive></widget>")


def card(title, x, y, w, h):
    return rect(x, y, w, h, CARD, CARD_HEADER) + rect(x, y, w, 28, CARD_HEADER) + \
        label(title, x + 10, y + 2, w - 20, 24, 12, True, NAVY)


def history_plot(x, y, w, h):
    def trace(name, ypv, rgb):
        return (f"<trace><name>{name}</name><x_pv>ca://{P}:HIST_MIN</x_pv><y_pv>ca://{ypv}</y_pv>"
                f"<axis>0</axis><trace_type>1</trace_type><line_width>2</line_width>"
                f"<color>{col(rgb)}</color></trace>")
    return (f'<widget type="xyplot" version="3.0.0"><name>TruthVsFit</name>'
            f"<x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<title>Deuteron P: model truth vs online fitter</title><show_toolbar>false</show_toolbar>"
            f"<x_axis><title>sim minutes before now</title><autoscale>false</autoscale>"
            f"<minimum>-120</minimum><maximum>0</maximum>"
            f"<log_scale>false</log_scale><show_grid>true</show_grid></x_axis>"
            f"<y_axes><y_axis><title>P (%)</title><autoscale>true</autoscale><minimum>-60</minimum><maximum>60</maximum><log_scale>false</log_scale>"
            f"<show_grid>true</show_grid><on_right>false</on_right></y_axis></y_axes>"
            f"<traces>{trace('truth', P + ':HIST_TRUE_P', BLUE)}{trace('fitter', P + ':HIST_FIT_P', RED)}"
            f"</traces></widget>")


def slider(pv, x, y, w, h, lo, hi):
    """A horizontal scaled slider (no scale: the marks are labels under it)."""
    return (f'<widget type="scaledslider" version="2.0.0"><name>{_name("Slider")}</name>'
            f"<pv_name>ca://{pv}</pv_name><x>{x}</x><y>{y}</y><width>{w}</width><height>{h}</height>"
            f"<horizontal>true</horizontal><limits_from_pv>false</limits_from_pv>"
            f"<minimum>{lo}</minimum><maximum>{hi}</maximum><increment>0.5</increment>"
            f"<show_scale>false</show_scale></widget>")


def warp_card(x, y, w):
    """Speed slider (0 paused, clicks at 1x), warp state, auto drop to 1x."""
    from cooldown_sim import warp
    w.append(card("Time warp", x, y, 660, 240))
    sx, sw = x + 20, 615
    w.append(slider(f"{P}:SPEED_POS_CMD", sx, y + 40, sw, 44, 0.0, warp.TOP))
    for text, pos in warp.MARKS.items():
        cx = sx + int(round(pos / warp.TOP * (sw - 24))) + 12
        w.append(label(text, cx - 30, y + 86, 60, 18, 9, text in ("pause", "1x"), MUTED, align=1))
    w.append(label("Speed now", x + 15, y + 112, 90, 26, 11, False, MUTED))
    w.append(update(f"{P}:SPEED_RBV", x + 105, y + 110, 110, 30, 14, True))
    w.append(led(f"{P}:WARP_ACTIVE", x + 230, y + 115, 20))
    w.append(update(f"{P}:WARP_ACTIVE", x + 256, y + 112, 130, 26, 11, True))
    w.append(label("Drop to 1x on alarms, trips, quenches", x + 15, y + 150, 300, 26, 11, False, MUTED))
    w.append(button("On", f"{P}:AUTO_DROP_CMD", 1, x + 320, y + 148, 60, 28))
    w.append(button("Off", f"{P}:AUTO_DROP_CMD", 0, x + 385, y + 148, 60, 28))
    w.append(update(f"{P}:AUTO_DROP_RBV", x + 455, y + 150, 80, 26, 11, True))
    w.append(label("The slider clicks at pause and 1x.  Automatic stages of the live cool-down "
                   "warp the clock (about a minute each), then give your speed back.",
                   x + 15, y + 185, 650, 44, 9, False, MUTED))


def world_card(x, y, w):
    """The live cool-down from warm (``--source warm``): Ells's world buttons."""
    w.append(card("Live cool-down (--source warm)", x, y, 680, 240))
    w.append(led(f"{P}:LIVE", x + 15, y + 38, 18))
    w.append(update(f"{P}:WORLD_PHASE", x + 40, y + 34, 300, 26, 12, True))
    w.append(update(f"{P}:WORLD_HINT", x + 345, y + 34, 300, 26, 10))
    bx, by = x + 15, y + 68
    w.append(button("Start Cool-down Sim", f"{P}:START_COOLDOWN_CMD", 1, bx, by, 170, 30, bg=GO_TINT))
    w.append(button("Target Stick Insert", f"{P}:INSERT_CMD", 1, bx + 178, by, 160, 30,
                    confirm="Insert the target stick? The pumps go off, T1/T3 and the NMR go down, "
                            "the fridge goes to ~4.2 K; then turn the backing pump and the Roots back on."))
    w.append(button("Warm up", f"{P}:WARMUP_CMD", 1, bx + 346, by, 100, 30,
                    confirm="Warm the cryostat up to room temperature?", bg=CAUTION_TINT))
    w.append(button("Reset to warm", f"{P}:RESET_WARM_CMD", 1, bx + 454, by, 176, 30,
                    confirm="Reset everything to warm and off at once?", bg=STOP_TINT))
    rows = (("Backing pump", "BACKING", ("On", 1), ("Off", 0)),
            ("Roots", "ROOTS", ("On", 1), ("Off", 0)),
            ("Shells vacuum", "SHELLS_LEAK", ("Leak", 1), ("Fix", 0)),
            ("Cell", "CELL_LEAK", ("Leak", 1), ("Fix", 0)))
    for i, (text, key, a, b) in enumerate(rows):
        cx = x + 15 + (i % 2) * 325
        cy = y + 108 + (i // 2) * 36
        w.append(label(text, cx, cy, 110, 28, 11, True))
        w.append(button(a[0], f"{P}:{key}_CMD", a[1], cx + 110, cy, 60, 28))
        w.append(button(b[0], f"{P}:{key}_CMD", b[1], cx + 174, cy, 60, 28))
        w.append(led(f"{P}:{key}_RBV", cx + 242, cy + 4, 20))
        w.append(update(f"{P}:{key}_RBV", cx + 266, cy, 50, 28, 10, True))
    yy = y + 182
    w.append(button("Magnet LHe Fill", f"{P}:MAGNET_FILL_CMD", 1, x + 15, yy, 140, 30))
    w.append(update(f"{P}:FILLING_RBV", x + 160, yy + 2, 70, 26, 10, True))
    for i, (text, pv) in enumerate((("Magnet LHe", "MAGNET_LEVEL"), ("Bath", "BATH_K"), ("Cell", "CELL_TORR"))):
        cx = x + 240 + i * 140
        w.append(label(text, cx, yy - 2, 135, 16, 9, False, MUTED))
        w.append(update(f"{P}:{pv}", cx, yy + 12, 135, 22, 11, True, prec=2))


def build() -> str:
    w = []
    w.append(rect(0, 0, W, H, WHITE))
    # banner
    w.append(rect(0, 0, W, 64, RED))
    w.append(label("SIMULATION - NOT LIVE HARDWARE", 20, 6, 760, 52, 26, True, WHITE))
    w.append(label("Genesis simulated cool-down: Sim Control", 800, 8, 580, 24, 13, True, WHITE, align=2))
    w.append(update(f"{P}:RUN_DIR", 800, 34, 580, 22, 9))

    # clock card
    # Elena Long (2026-11-04): the live cool-down and the time warp go on top
    world_card(20, 80, w)
    warp_card(720, 80, w)

    x, y = 20, 335
    w.append(card("Sim clock", x, y, 680, 250))
    w.append(label("Sim time (lab-local)", x + 15, y + 40, 200, 24, 11, False, MUTED))
    w.append(update(f"{P}:SIM_DATETIME", x + 15, y + 64, 330, 40, 20, True))
    w.append(led(f"{P}:RUNNING", x + 360, y + 72, 24))
    w.append(update(f"{P}:RUNNING", x + 392, y + 70, 110, 28, 12, True))
    w.append(label("Speed", x + 515, y + 40, 80, 24, 11, False, MUTED))
    w.append(update(f"{P}:SPEED_RBV", x + 515, y + 64, 140, 40, 18, True))
    w.append(button("Run", f"{P}:RUN_CMD", 1, x + 15, y + 118, 100, 34, bg=GO_TINT))
    w.append(button("Pause", f"{P}:RUN_CMD", 0, x + 125, y + 118, 100, 34, bg=CAUTION_TINT))
    for i, s in enumerate((1, 10, 60, 300, 600)):
        w.append(button(f"{s}x", f"{P}:SPEED_CMD", s, x + 245 + i * 62, y + 118, 56, 34))
    for i, m in enumerate((-60, -10, 10, 60)):
        w.append(button(f"{m:+d} min", f"{P}:JUMP_MIN_CMD", m, x + 15 + i * 98, y + 162, 92, 30))
    w.append(label("Seek to", x + 410, y + 162, 60, 30, 11, False, MUTED))
    w.append(entry(f"{P}:SEEK_CMD", x + 470, y + 163, 195, 28, "YYYY-MM-DD HH:MM, lab-local"))
    w.append(label("Record", x + 15, y + 205, 60, 24, 10, False, MUTED))
    w.append(update(f"{P}:RECORD_START", x + 75, y + 205, 200, 24, 10))
    w.append(label("to", x + 280, y + 205, 25, 24, 10, False, MUTED))
    w.append(update(f"{P}:RECORD_END", x + 305, y + 205, 200, 24, 10))
    w.append(led(f"{P}:ENGINE_OK", x + 520, y + 207, 18))
    w.append(update(f"{P}:ENGINE_OK", x + 545, y + 205, 120, 24, 10))

    # session card
    x, y = 720, 335
    w.append(card("Session", x, y, 660, 250))
    for i, (lab, pv) in enumerate((("Mode", "MODE"), ("Scenario", "SCENARIO"), ("Source", "SOURCE"))):
        w.append(label(lab, x + 15, y + 40 + i * 30, 90, 26, 11, False, MUTED))
        w.append(update(f"{P}:{pv}", x + 105, y + 40 + i * 30, 300, 26, 11, True))
    w.append(label("Window", x + 15, y + 130, 90, 26, 11, False, MUTED))
    w.append(update(f"{P}:WINDOW", x + 105, y + 130, 540, 26, 10))
    w.append(label("Logbook note", x + 15, y + 165, 110, 28, 11, False, MUTED))
    w.append(entry(f"{P}:NOTE_CMD", x + 125, y + 165, 420, 28, "type a note and press Enter: "
                                                                "stamped with sim and wall time"))
    w.append(button("Mark", f"{P}:MARK_CMD", 1, x + 555, y + 165, 90, 28))
    w.append(label("Last", x + 15, y + 200, 60, 26, 11, False, MUTED))
    w.append(update(f"{P}:LAST_EVENT", x + 75, y + 200, 430, 26, 10))
    w.append(button("End session", f"{P}:END_SESSION_CMD", 1, x + 515, y + 198, 130, 30,
                    confirm="End the simulated cool-down? All replay IOCs will stop and the "
                            "after-action report will be written.", bg=STOP_TINT))

    # faults card
    x, y = 20, 600
    w.append(card("Instrument faults (emulated hardware)", x, y, 680, 330))
    rows = (len(FAULT_INSTRUMENTS) + 1) // 2           # two columns
    for i, inst in enumerate(FAULT_INSTRUMENTS):
        xx = x + 15 + (i // rows) * 335
        yy = y + 38 + (i % rows) * 35
        key = inst.upper()
        w.append(label(inst, xx, yy, 140, 28, 10, True))
        w.append(combo(f"{P}:FAULT_{key}_CMD", xx + 140, yy, 115, 28))
        w.append(update(f"{P}:FAULT_{key}_RBV", xx + 260, yy, 60, 28, 10, True))
    w.append(label("none / refuse (unplugged) / absent / silent / garbage / nak", x + 15, y + 300,
                   650, 22, 9, False, MUTED))

    # target model card
    x, y = 720, 600
    w.append(card("Target model (truth, closed loop)", x, y, 660, 330))
    w.append(led(f"{P}:MODEL_ACTIVE", x + 15, y + 40, 18))
    w.append(update(f"{P}:MODEL_ACTIVE", x + 40, y + 37, 200, 24, 11, True))
    truth = (("P", "TRUE_P"), ("Q", "TRUE_Q"), ("Q (1 temp)", "TRUE_Q_BOLTZMANN"),
             ("T cup", "TRUE_T_LATTICE"), ("T bath", "TRUE_T_BATH"), ("T spin", "TRUE_T_SPIN"),
             ("Heat (W)", "HEAT_TOTAL"), ("Boil-off +slm", "BOILOFF_DELTA"), ("MW freq", "MW_FREQ"),
             ("Fitter P", "FIT_P"), ("Fit - truth", "FIT_RESID_P"), ("Quench", "QUENCH_LEVEL"),
             ("NMR centre", "NMR_CENTER"), ("NMR span", "NMR_SPAN"), ("MW drive", "MW_DRIVE"))
    for i, (lab, pv) in enumerate(truth):
        cx = x + 15 + (i % 3) * 215
        cy = y + 64 + (i // 3) * 23
        w.append(label(lab, cx, cy, 95, 26, 10, False, MUTED))
        w.append(update(f"{P}:{pv}", cx + 95, cy, 110, 26, 11, True, prec=3))
    yy = y + 186
    # NMR centre / span: 0 = follow the record
    inputs = (("NMR centre MHz", "NMR_CENTER_MHZ_CMD"), ("NMR span MHz", "NMR_SPAN_MHZ_CMD"),
              ("Line offset MHz", "FIELD_OFFSET_MHZ_CMD"),
              ("NMR noise (x)", "NMR_NOISE_X_CMD"), ("NMR phase deg", "NMR_PHASE_DEG_CMD"),
              ("Coldboard W", "CB_HEAT_W_CMD"),
              ("MW freq GHz", "MW_FREQ_GHZ_CMD"), ("MW power dB", "MW_POWER_DB_CMD"),
              ("MW UCA V", "MW_UCA_V_CMD"))
    for i, (lab, pv) in enumerate(inputs):
        cx = x + 15 + (i % 3) * 215
        cy = yy + (i // 3) * 29
        w.append(label(lab, cx, cy, 112, 26, 10, False, MUTED))
        w.append(entry(f"{P}:{pv}", cx + 112, cy, 93, 26))
    yb = y + 278
    w.append(button("MW on", f"{P}:MW_ON_CMD", 1, x + 15, yb, 70, 30))
    w.append(button("MW off", f"{P}:MW_ON_CMD", 0, x + 89, yb, 70, 30))
    # the DAQ's quick tune: microwave frequency to the best P-up / P-down value
    w.append(button("Magic +", f"{P}:MAGIC_PLUS_CMD", 1, x + 163, yb, 72, 30, bg=GO_TINT))
    w.append(button("Magic -", f"{P}:MAGIC_MINUS_CMD", 1, x + 239, yb, 72, 30, bg=CAUTION_TINT))
    w.append(button("Take baseline", f"{P}:TAKE_BASELINE_CMD", 1, x + 315, yb, 112, 30))
    w.append(button("QUENCH", f"{P}:QUENCH_CMD", 1, x + 431, yb, 84, 30,
                    confirm="Inject a quench-like warm-up into the simulated target?", bg=STOP_TINT))
    w.append(button("Clear quench", f"{P}:QUENCH_CMD", 0, x + 519, yb, 120, 30))

    # autopilot + navigation card
    x, y = 20, 945
    w.append(card("Autopilot (replays the logged operator actions)", x, y, 680, 230))
    for i, leg in enumerate(AUTOPILOT_LEGS):
        yy = y + 40 + i * 40
        key = leg.upper()
        w.append(label({"mw": "Microwave", "ssrf": "ssRF burns", "fit": "Fitter"}[leg],
                       x + 15, yy, 140, 30, 11, True))
        w.append(button("Human", f"{P}:AUTOPILOT_{key}_CMD", 0, x + 160, yy, 100, 30))
        w.append(button("Autopilot", f"{P}:AUTOPILOT_{key}_CMD", 1, x + 270, yy, 100, 30))
        w.append(led(f"{P}:AUTOPILOT_{key}_RBV", x + 385, yy + 5, 20))
        w.append(update(f"{P}:AUTOPILOT_{key}_RBV", x + 412, yy + 2, 120, 26, 11, True))
    w.append(label("Live operator screens (unchanged):", x + 15, y + 165, 300, 24, 10, False, MUTED))
    for i, (text, bob) in enumerate((("Cryo", "genesis_cryo.bob"), ("Microwave", "genesis_microwave.bob"),
                                     ("ssRF", "genesis_ssrf.bob"), ("NMR fitter", "genesis_ssrf_fitter.bob"))):
        w.append(open_button(text, f"../../gui/{bob}", x + 15 + i * 165, y + 190, 155, 30))

    w.append(history_plot(720, 945, 660, 230))

    body = "\n  ".join(w)
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<display version="2.0.0">\n'
            f"  <name>Genesis Sim Control</name>\n  <width>{W}</width>\n  <height>{H}</height>\n"
            f"  <background_color>{col(WHITE)}</background_color>\n  {body}\n</display>\n")


def main():
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
