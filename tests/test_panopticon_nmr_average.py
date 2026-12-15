"""The Panopticon NMR plot's sweep average (Elena Long, 2026-12-09).

The NMR card's Average button, sweep-count box and fill bar average the
fitter's processed sweeps for that one plot.  It is done by the screen alone,
in local display variables: no PV is written (the fitter's included), and the
fits and every other screen keep single sweeps.

These tests run the plot's Jython script (tools/make_panopticon.py,
NMR_AVERAGE_SCRIPT) in CPython, with stand-ins for Phoebus's PVs and widget.
"""

import importlib.util
import math
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NPTS, FULL = 50, 80                       # sweep points; the waveform's NaN-padded length
FREQS = [32.2 + 0.01 * i for i in range(NPTS)] + [float("nan")] * (FULL - NPTS)


def _generator():
    spec = importlib.util.spec_from_file_location("make_panopticon", ROOT / "tools" / "make_panopticon.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


GEN = _generator()


class PV:
    def __init__(self, value, stamp=None):
        self.value, self.stamp, self.writes = value, stamp, []

    def write(self, value):
        self.value = value
        self.writes.append(value)


class PVUtil:
    @staticmethod
    def getDoubleArray(pv):
        return list(pv.value)

    @staticmethod
    def getDouble(pv):
        return float(pv.value)

    @staticmethod
    def getTimeString(pv):
        if pv.stamp is None:
            raise RuntimeError("no time stamp")
        return pv.stamp


class Widget:
    def __init__(self):
        self.user, self.props = {}, {}

    def getUserData(self, key):
        return self.user.get(key)

    def setUserData(self, key, value):
        self.user[key] = value

    def setPropertyValue(self, name, value):
        self.props[name] = value


@pytest.fixture(autouse=True)
def phoebus_modules(monkeypatch):
    names = ("org", "org.csstudio", "org.csstudio.display", "org.csstudio.display.builder",
             "org.csstudio.display.builder.runtime", "org.csstudio.display.builder.runtime.script")
    for name in names:
        monkeypatch.setitem(sys.modules, name, types.ModuleType(name))
    sys.modules["org.csstudio.display.builder.runtime.script"].PVUtil = PVUtil


class Plot:
    """The NMR plot: its script's PVs, run as Phoebus would on each trigger."""

    def __init__(self, timestamps=True):
        self.widget = Widget()
        self.timestamps = timestamps
        self.n_sweeps = 0
        self.data = PV([float("nan")] * FULL, self._stamp())
        self.freqs = PV(list(FREQS))
        self.on, self.n = PV(0.0), PV(10.0)
        self.fill, self.avg = PV(0.0), PV([0.0])
        self.pvs = [self.data, self.freqs, self.on, self.n, self.fill, self.avg]

    def _stamp(self):
        return f"2026-12-09 12:00:{self.n_sweeps:02d}.000" if self.timestamps else None

    def run(self):
        exec(GEN.NMR_AVERAGE_SCRIPT, {"widget": self.widget, "pvs": self.pvs})

    def sweep(self, level, npts=NPTS, freqs=None, values=None):
        self.n_sweeps += 1
        if freqs is not None:
            self.freqs.value = list(freqs)
        values = values if values is not None else [float(level)] * npts
        self.data.value = list(values) + [float("nan")] * (len(self.freqs.value) - len(values))
        self.data.stamp = self._stamp()
        self.run()

    def set(self, pv, value):
        pv.value = float(value)
        self.run()

    def shown(self):
        """What the plot shows: the averaged trace while it is visible, else the sweep."""
        if self.widget.props.get("traces[1].visible"):
            assert self.widget.props.get("traces[0].visible") is False
            out = list(self.avg.value)
            assert len(out) == len(self.freqs.value) and all(math.isnan(v) for v in out[NPTS:])
            return out[:NPTS]
        return list(self.data.value[:NPTS])


def level(values):
    assert len(set(values)) == 1, values
    return values[0]


def test_off_the_plot_shows_each_sweep_and_writes_nothing_but_its_own_bar():
    plot = Plot()
    for lvl in (1, 2, 3):
        plot.sweep(lvl)
        assert level(plot.shown()) == lvl
    assert plot.avg.writes == []
    assert plot.fill.value == 0.0
    assert plot.widget.props == {"traces[0].visible": True, "traces[1].visible": False}


def test_on_fills_to_the_goal_then_stays_full_and_rolls():
    plot = Plot()
    plot.set(plot.n, 4)
    plot.sweep(1)
    plot.set(plot.on, 1)                         # the sweep on screen is the first in the average
    fills = [plot.fill.value]
    for lvl in (2, 3, 4, 9, 11):
        plot.sweep(lvl)
        fills.append(plot.fill.value)
    assert fills == [25.0, 50.0, 75.0, 100.0, 100.0, 100.0]
    assert level(plot.shown()) == pytest.approx((4 + 9 + 11 + 3) / 4)


def test_controls_alone_add_no_sweep():
    plot = Plot()
    plot.sweep(2)
    plot.set(plot.on, 1)
    plot.set(plot.n, 5)
    plot.set(plot.n, 6)
    assert plot.fill.value == pytest.approx(100 / 6)
    assert level(plot.shown()) == 2


def test_off_empties_the_average_and_on_again_starts_afresh():
    plot = Plot()
    plot.set(plot.n, 3)
    plot.set(plot.on, 1)
    for lvl in (1, 2, 3):
        plot.sweep(lvl)
    assert plot.fill.value == 100.0
    plot.set(plot.on, 0)
    assert plot.fill.value == 0.0
    assert level(plot.shown()) == 3                          # back to the sweep itself
    plot.sweep(7)
    assert plot.fill.value == 0.0
    plot.set(plot.on, 1)
    assert plot.fill.value == pytest.approx(100 / 3)
    assert level(plot.shown()) == 7


def test_changing_the_goal_while_on():
    plot = Plot()
    plot.set(plot.n, 5)
    plot.set(plot.on, 1)
    for lvl in (2, 3, 4, 5):                             # 4 of 5
        plot.sweep(lvl)
    plot.set(plot.n, 2)                                  # smaller: the newest two
    assert plot.fill.value == 100.0
    assert level(plot.shown()) == pytest.approx(4.5)
    plot.set(plot.n, 8)                                  # larger: fills on from there
    assert plot.fill.value == 25.0
    plot.set(plot.n, 0)                                  # kept within 1..500
    assert plot.fill.value == 100.0
    plot.set(plot.n, 10**6)
    assert plot.fill.value == pytest.approx(100 / GEN.AVG_MAX_SWEEPS)


def test_a_new_frequency_axis_starts_the_average_again():
    plot = Plot()
    plot.set(plot.on, 1)
    plot.sweep(1)
    plot.sweep(3)
    assert plot.fill.value == 20.0
    shifted = [f + 0.001 for f in FREQS[:NPTS]] + [float("nan")] * (FULL - NPTS)
    plot.sweep(7, freqs=shifted)
    assert plot.fill.value == 10.0 and level(plot.shown()) == 7


def test_nan_points_are_skipped_not_spread():
    plot = Plot()
    plot.set(plot.n, 3)
    a, b = [2.0] * NPTS, [4.0] * NPTS
    a[0] = b[1] = a[2] = b[2] = float("nan")
    plot.sweep(0, values=a)
    plot.set(plot.on, 1)
    plot.sweep(0, values=b)
    out = plot.shown()
    assert out[0] == 4 and out[1] == 2 and math.isnan(out[2]) and out[3] == 3


def test_without_time_stamps_new_numbers_mark_a_new_sweep():
    plot = Plot(timestamps=False)
    plot.set(plot.on, 1)
    plot.sweep(1)
    plot.set(plot.n, 10)                                  # same numbers: not a new sweep
    plot.sweep(3)
    assert plot.fill.value == 20.0
    assert level(plot.shown()) == 2


def test_no_fitter_yet_is_harmless():
    plot = Plot()
    plot.freqs.value = []
    plot.data.value = []
    plot.set(plot.on, 1)
    assert plot.fill.value == 0.0 and plot.avg.writes == []


def test_script_is_jython_2_and_writes_only_its_local_variables():
    text = GEN.NMR_AVERAGE_SCRIPT
    assert "f\"" not in text and "f'" not in text and "nonlocal" not in text
    compile(text, "nmr_average", "exec")
    assert "writePV" not in text and "ca://" not in text
    for pv in (GEN.AVG_ON, GEN.AVG_N, GEN.AVG_FILL, GEN.AVG_DATA):
        assert pv.startswith("loc://") and "$(DID)" in pv
