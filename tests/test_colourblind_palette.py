"""Colour-blind-safe Genesis screens (Elena Long, 2026-12-21).

A shift worker is red/green colour-blind.  Ells's scheme:

* status everywhere: OK / on a blue-leaning green, alarm vermillion, warning
  yellow, off / inactive grey, never Phoebus's dark-green LED "off";
* the Panopticon's thermometry: the fridge thermometers in four families by
  where they sit (upper insert blues, separator purples, lower golds, target
  cup greys; one family of thirteen blues was too close to tell apart on the
  small plot), the magnet's oranges to browns, lighter = physically higher
  within a family; the vapour-pressure trace electric violet, far from all of
  them (Phoebus 5.0.5 draws no dotted trace), its readout's text the same;
* every other plot: the Okabe-Ito colours, no red against green;
* Phoebus's own named alarm colours (alarm borders, default LEDs) the same,
  from configs/phoebus/genesis_colors.def.
"""

from __future__ import annotations

import glob
import importlib.util
import itertools
import math
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUI = ROOT / "gui"
SCREENS = sorted(GUI.glob("*.bob")) + sorted((ROOT / "archive_2" / "gui").glob("*.bob")) + \
    sorted((ROOT / "cooldown_sim" / "gui").glob("*.bob"))
TRENDS = sorted(GUI.glob("*.plt"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pan = _load("make_panopticon", ROOT / "tools" / "make_panopticon.py")
trend_colours = _load("trend_colours", ROOT / "tools" / "trend_colours.py")

STATUS = {pan.STATUS_OK, pan.ALARM, pan.WARNING, pan.OFF}


# ------------------------------------------------------------ colour science
def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lab(rgb):
    """CIE L*a*b* (D65) of an sRGB colour."""
    r, g, b = (_lin(c) for c in rgb)
    xyz = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b,
           0.2126729 * r + 0.7151522 * g + 0.0721750 * b,
           0.0193339 * r + 0.1191920 * g + 0.9503041 * b)
    f = [t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29
         for t in (xyz[0] / 0.95047, xyz[1] / 1.0, xyz[2] / 1.08883)]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def lch(rgb):
    L, a, b = lab(rgb)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def delta_e(c1, c2):
    return math.dist(lab(c1), lab(c2))


def saturated_red_or_green(rgb):
    """A red or a green of the kind a red/green colour-blind eye confuses:
    hue 110-155 deg with chroma >= 25 (the greens), or hue 15-48 deg with
    chroma >= 45 (the reds).  The OK blue-green (164 deg), the alarm
    vermillion (56 deg) and the magnet browns (52 deg and up) are outside."""
    _L, C, h = lch(rgb)
    return (110 <= h <= 155 and C >= 25) or (15 <= h <= 48 and C >= 45)


def _rgb(node):
    return tuple(int(node.get(k)) for k in ("red", "green", "blue"))


# ------------------------------------------------------------ thermometry
def fridge_physical_order():
    """Fridge thermometers and T1 / T3, top to bottom in the insert drawing."""
    marks = {s: xy for s, xy in pan.CARTOON_MARKERS.items() if s in pan.FRIDGE_T}
    assert set(marks) == set(pan.FRIDGE_T)
    return sorted(marks, key=lambda s: marks[s][1])


def test_fridge_order_is_the_drawings():
    # F8 sits above F7 in the insert
    assert fridge_physical_order() == ["F1", "F2", "F3", "F4", "F5", "F6", "F8", "F7", "F9", "F10",
                                       "F11", "T1", "T3"]


@pytest.mark.parametrize("family", ["fridge", "magnet"])
def test_thermometry_shades_darken_downwards(family):
    colours = {**pan.FRIDGE_T, **pan.MAGNET_T}
    groups = ([list(names) for _f, names in pan.FRIDGE_FAMILIES] if family == "fridge"
              else [["M1", "M2", "M3", "M4", "M5"]])
    for order in groups:
        ls = [lch(colours[s])[0] for s in order]
        # strictly darker going down, in clear steps
        assert all(a - b >= 3 for a, b in zip(ls, ls[1:])), list(zip(order, ls))
        # the lightest still shows as a line on white; the darkest is not black
        assert ls[0] <= 82, (order[0], ls[0])
        assert ls[-1] >= 20, (order[-1], ls[-1])
        if family == "magnet":
            assert lch(colours[order[-1]])[1] >= 40
        # neighbours in a family clearly different, not just noticeably
        for a, b in zip(order, order[1:]):
            assert delta_e(colours[a], colours[b]) >= (12 if family == "fridge" else 5), (a, b)


def test_fridge_families_follow_the_insert_top_to_bottom():
    families = dict(pan.FRIDGE_FAMILIES)
    assert [s for _f, names in pan.FRIDGE_FAMILIES for s in names] == fridge_physical_order()
    assert set(families) == {"blue", "purple", "gold", "grey"}
    bands = {"blue": (240, 295), "purple": (330, 345), "gold": (80, 100)}
    for fam, names in families.items():
        for s in names:
            _L, C, h = lch(pan.FRIDGE_T[s])
            if fam == "grey":
                assert C < 3, s
            else:
                lo, hi = bands[fam]
                assert lo <= h <= hi and C >= 25, (fam, s, h, C)


def test_fridge_traces_are_told_apart_and_the_magnet_is_another_family():
    fridge = list(pan.FRIDGE_T.items())
    # one plot holds all thirteen: every pair clearly different (CIE76 dE)
    worst = min((delta_e(a, b), x, y) for (x, a), (y, b) in itertools.combinations(fridge, 2))
    assert worst[0] >= 14, worst
    # the magnet's oranges to browns: their own hue band, apart from every fridge colour
    assert all(50 <= lch(c)[2] <= 80 for c in pan.MAGNET_T.values())
    assert min(delta_e(a, b) for _x, a in fridge for b in pan.MAGNET_T.values()) >= 15
    assert not any(saturated_red_or_green(c) for c in [*pan.FRIDGE_T.values(), *pan.MAGNET_T.values()])


def test_vapour_pressure_trace_and_readout_are_violet():
    assert pan.VAPOR_TRACE[2] == pan.VAPOR_RGB
    assert min(delta_e(pan.VAPOR_RGB, c) for c in pan.FRIDGE_T.values()) >= 40
    assert pan.contrast(pan.VAPOR_RGB, (255, 255, 255)) >= 4.5           # readable as text on white
    root = ET.parse(GUI / "genesis_panopticon.bob").getroot()
    value = next(w for w in root.iter("widget") if w.findtext("name") == "VaporTemp_Value")
    assert _rgb(value.find("foreground_color/color")) == pan.VAPOR_RGB
    for path in (GUI / "genesis_panopticon.bob", GUI / "genesis_cryo_fridge.bob"):
        traces = [t for t in ET.parse(path).getroot().iter("trace")
                  if (t.findtext("y_pv") or "").endswith(":VapT")]
        assert traces and all(_rgb(t.find("color/color")) == pan.VAPOR_RGB for t in traces), path.name


def test_readout_boxes_are_readable():
    # every thermometer's number in the insert drawing, on its colour
    for s, rgb in {**pan.FRIDGE_T, **pan.MAGNET_T}.items():
        assert pan.contrast(rgb, pan.ink(rgb)) >= 3.9, s


def test_thermometers_keep_their_colour_on_every_screen():
    colours = {**pan.FRIDGE_T, **pan.MAGNET_T}
    seen = 0
    for path in SCREENS:
        for trace in ET.parse(path).getroot().iter("trace"):
            m = re.search(r":((?:F|M)\d+|T[13])_TI$", trace.findtext("y_pv") or "")
            if m:
                assert _rgb(trace.find("color/color")) == colours[m.group(1)], (path.name, m.group(1))
                seen += 1
    for path in TRENDS:
        for pv in ET.parse(path).getroot().iter("pv"):
            m = re.search(r":((?:F|M)\d+|T[13])_TI$", pv.findtext("name") or "")
            if m:
                c = pv.find("color")
                assert tuple(int(c.findtext(k)) for k in ("red", "green", "blue")) == colours[m.group(1)]
                seen += 1
    assert seen >= 13 + 5 + 11 + 7


# ------------------------------------------------------------ status
def test_every_led_says_its_colours_and_uses_the_status_set():
    leds = 0
    for path in SCREENS:
        for w in ET.parse(path).getroot().iter("widget"):
            if w.get("type") != "led":
                continue
            leds += 1
            on, off = w.find("on_color/color"), w.find("off_color/color")
            assert on is not None and off is not None, (path.name, w.findtext("name"))
            assert on.get("name") is None and off.get("name") is None
            assert _rgb(on) in STATUS and _rgb(off) in STATUS, (path.name, w.findtext("name"))
            assert _rgb(on) != _rgb(off), (path.name, w.findtext("name"))
    assert leds > 100


def test_no_red_or_green_anywhere_on_the_screens():
    """No saturated red or green in any colour of any screen or trend: status,
    traces, buttons, labels and drawings alike."""
    bad = []
    for path in SCREENS:
        for c in ET.parse(path).getroot().iter("color"):
            if c.get("red") is not None and saturated_red_or_green(_rgb(c)):
                bad.append((path.name, _rgb(c)))
    for path in TRENDS:
        for c in ET.parse(path).getroot().iter("color"):
            if c.findtext("red") is not None:
                rgb = tuple(int(c.findtext(k)) for k in ("red", "green", "blue"))
                if saturated_red_or_green(rgb):
                    bad.append((path.name, rgb))
    assert not bad, bad


def test_the_old_reds_and_greens_are_gone_from_the_generators():
    old = ("(0, 255, 0)", "(0, 128, 0)", "(60, 100, 60)", "(255, 0, 0)", "(200, 30, 30)", "(200, 50, 50)",
           "(30, 160, 70)", "(0, 140, 60)", "(0, 140, 40)", "(200, 40, 40)", "(190, 20, 20)")
    for rel in ("tools/make_panopticon.py", "tools/make_magnet_screen.py", "tools/make_pumping_cart.py",
                "tools/make_cryo_screens.py", "cooldown_sim/gui/make_sim_control.py"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert not [o for o in old if o in text], rel


# ------------------------------------------------------------ plots
OKABE = set(pan.OKABE_ITO.values())
GREYS = {(110, 110, 110)}                        # the boil-off heat's baseline


def test_plots_use_okabe_ito_or_thermometer_colours():
    thermometers = {**pan.FRIDGE_T, **pan.MAGNET_T}
    for path in SCREENS:
        for w in ET.parse(path).getroot().iter("widget"):
            if w.get("type") not in ("xyplot", "stripchart"):
                continue
            colours = []
            traces = list(w.iter("trace"))
            for trace in traces:
                if trace.find("color/color") is None:
                    # Phoebus's default colour (archive_2's history plots):
                    # one trace alone, so nothing to confuse it with
                    assert len(traces) == 1, (path.name, w.findtext("name"))
                    continue
                rgb = _rgb(trace.find("color/color"))
                y = trace.findtext("y_pv") or ""
                if re.search(r":((?:F|M)\d+|T[13])_TI$", y):
                    continue                      # test_thermometers_keep_their_colour_on_every_screen
                assert rgb in OKABE | GREYS | {pan.VAPOR_RGB}, (path.name, w.findtext("name"),
                                                                trace.findtext("name"), rgb)
                if rgb == pan.OKABE_ITO["yellow"]:
                    pytest.fail(f"{path.name}: yellow is too pale for a line on white")
                colours.append(rgb)
            assert not (set(thermometers.values()) & set(colours))
    for path in TRENDS:
        for pv in ET.parse(path).getroot().iter("pv"):
            if re.search(r":((?:F|M)\d+|T[13])_TI$", pv.findtext("name") or ""):
                continue
            c = pv.find("color")
            rgb = tuple(int(c.findtext(k)) for k in ("red", "green", "blue"))
            assert rgb in OKABE and rgb != pan.OKABE_ITO["yellow"], (path.name, pv.findtext("display_name"))


def test_polarization_title_names_its_colours():
    names = {"blue": pan.OKABE_ITO["blue"], "black": pan.OKABE_ITO["black"],
             "purple": pan.OKABE_ITO["reddish purple"], "orange": pan.OKABE_ITO["orange"]}
    root = ET.parse(GUI / "genesis_panopticon.bob").getroot()
    plot = next(w for w in root.iter("widget") if w.findtext("name") == "Trend_Polarization")
    said = dict(re.findall(r"([A-Za-z ]+?) \((\w+)\)(?:, |$)", plot.findtext("title")))
    traces = {t.findtext("name"): _rgb(t.find("color/color")) for t in plot.iter("trace")}
    assert set(said) == set(traces) == {"P area", "P fit", "Q fit", "Q eq"}
    for name, colour in said.items():
        assert traces[name] == names[colour], name


def test_trends_are_current():
    for path in TRENDS:
        text = path.read_text(encoding="utf-8")
        assert trend_colours.recolour(text) == text, f"run: python tools/trend_colours.py ({path.name})"


# ------------------------------------------------------------ Phoebus named colours
DEF = ROOT / "configs" / "phoebus" / "genesis_colors.def"
INIS = sorted((ROOT / "configs" / "phoebus").glob("*.ini"))
KEY = "org.csstudio.display.builder.model/color_files"


def _named():
    out = {}
    for line in DEF.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, value = (s.strip() for s in line.split("=", 1))
        if value in out:
            out[name] = out[value]
        elif re.fullmatch(r"[\d ,]+", value):
            out[name] = tuple(int(v) for v in value.split(","))[:3]
        else:
            raise AssertionError(line)
    return out


def test_colour_file_is_the_status_scheme():
    named = _named()
    assert named["OK"] == pan.STATUS_OK and named["On"] == pan.STATUS_OK
    assert named["MINOR"] == pan.WARNING and named["MAJOR"] == pan.ALARM and named["Off"] == pan.OFF
    assert named["STOP"] == pan.ALARM
    # it replaces Phoebus's built-in file, so it defines every predefined name
    for name in ("INVALID", "DISCONNECTED", "Text", "ActiveText", "Background", "Read_Background",
                 "Write_Background", "Button_Background"):
        assert name in named, name
    assert not any(saturated_red_or_green(c) for c in named.values())


@pytest.mark.parametrize("ini", INIS, ids=lambda p: p.name)
def test_every_phoebus_settings_file_names_the_colour_file(ini):
    lines = [l for l in ini.read_text(encoding="utf-8").splitlines() if l.startswith(KEY + "=")]
    assert lines == [f"{KEY}=configs/phoebus/genesis_colors.def"]
    assert (ROOT / lines[0].split("=", 1)[1]).is_file()


def test_the_simulator_names_the_colour_file(tmp_path):
    from cooldown_sim import phoebus
    ini = phoebus.write_ini(tmp_path, [6116]).read_text(encoding="utf-8")
    value = next(l.split("=", 1)[1] for l in ini.splitlines() if l.startswith(KEY + "="))
    assert "\\" not in value and Path(value).is_absolute() and Path(value).resolve() == DEF.resolve()


def _phoebus_lib():
    home = os.environ.get("PHOEBUS_HOME")
    candidates = [Path(home) / "lib"] if home else []
    candidates += [Path(p) for p in sorted(glob.glob(str(Path.home() / "phoebus" / "product-*" / "lib")),
                                           reverse=True)]
    return next((p for p in candidates if p.is_dir()), None)


def test_phoebus_takes_its_named_colours_from_the_file():
    """With the installed Phoebus: the live settings file makes the alarm and
    LED colours the scheme's, even for a colour a .bob names with other numbers."""
    lib = _phoebus_lib()
    if lib is None or not shutil.which("java"):
        pytest.skip("no Phoebus installed (set PHOEBUS_HOME) or no java")
    result = subprocess.run(["java", "-cp", str(lib / "*"), str(ROOT / "tests/phoebus/GenesisColorsCheck.java"),
                             "configs/phoebus/panopticon_live.ini"], cwd=ROOT, capture_output=True, text=True,
                            timeout=240)
    assert result.returncode == 0, result.stdout + result.stderr
    seen = dict(line.rsplit(" ", 1) for line in result.stdout.splitlines()
                if line.startswith(("named ", "widget ")))
    rgb = lambda c: ",".join(map(str, c))
    assert seen["named OK"] == rgb(pan.STATUS_OK) and seen["named On"] == rgb(pan.STATUS_OK)
    assert seen["named MINOR"] == rgb(pan.WARNING) and seen["named MAJOR"] == rgb(pan.ALARM)
    assert seen["named Off"] == rgb(pan.OFF)
    assert seen["widget DefaultLed.on_color"] == rgb(pan.STATUS_OK)
    assert seen["widget DefaultLed.off_color"] == rgb(pan.OFF)
    assert seen["widget NamedOK.foreground_color"] == rgb(pan.STATUS_OK)
    assert "Cannot load colors" not in result.stderr
