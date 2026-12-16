"""
logic_devices/trend_history.py - recent history of trended PVs, served as arrays.

Why this exists
---------------
A Phoebus strip chart only plots values that arrive while its display is
open, so every trend on the Panopticon starts blank whenever the screen is
opened or reloaded.  Phoebus can back-fill a strip chart only from an archive
data source it knows (an Archiver Appliance, an RDB); the Genesis archiver
(logic_devices/archiver.py) writes per-PV CSV files, which Phoebus cannot read.

This IOC keeps the last few hours of each configured PV in a ring buffer and
publishes it as waveform PVs, so an XY plot shows the history the moment it
connects.  At start-up it back-fills the buffers from the archiver's CSV files,
so a restart of Genesis or of Phoebus still shows the history.

PVs (prefix from settings.yaml, e.g. UNH:GEN:HIST)

    <GROUP>:TIME       waveform  sample times relative to T_REF, in the group's
                                 time_unit (min or h): negative, newest = 0
    <GROUP>:<KEY>      waveform  the source PV's samples (x scale), same length
    <GROUP>:T_REF      aIn       epoch seconds of TIME = 0 (the newest sample)
    <GROUP>:<KEY>_NOW  aIn       the latest converted value, for sources with a
                                 unit_pv (a read-back in the shown unit)
    Hist_Status        mbbIn     Starting / Running / Error
    Hist_Sources       longIn    source PVs configured
    Hist_Connected     longIn    source PVs currently connected
    Hist_Backfilled    longIn    samples loaded from the archive at start-up

Every array of a group has the same, fixed length (window / interval, at most
MAX_POINTS) and is ordered oldest first.  Slots not filled yet are at the
START of the arrays: their TIME continues the sample grid backwards and their
values are NaN, so a plot draws nothing there and no line runs back across the
plot from a padded tail.  A gap in the samples (the IOC or the archiver was not
running, the clock jumped forward) gets one NaN sample, which breaks the line.

Time base
---------
Wall-clock epoch seconds (time.time()), the same clock the archiver stamps its
rows with (datetime.now(), local time).

Simulated time (Elena Long, 2026-11-04): with ``time_pv`` set (only the
cool-down simulator sets it, to its UNH:GEN:SIM:SIM_TIME), "now" is that PV's
latest value, so the plots read in simulated time whatever the simulation's
speed: a 4 h cool-down run at 200x looks like a 4 h cool-down.  The archive
back-fill (wall-stamped) is skipped, nothing is sampled until the first value
arrives, and the jumps between ticks at high speed are not marked as gaps.

Back-fill
---------
Archiver rows are written on a relative deadband or after ``time_increment``
seconds, so they are irregular.  Each sample time of the window takes the last
archived value at or before it (sample-and-hold), unless that row is older than
``max_hold`` seconds, in which case the sample is NaN (a gap).  Rows whose value
is not a number (the archiver writes the disconnect object when a PV drops
out) are NaN, so disconnects show as gaps too.

Values are float32 and arrays at most MAX_POINTS long, so every waveform stays
below the default EPICS_CA_MAX_ARRAY_BYTES (16 kB) of clients that never set it.

settings.yaml

    trend_history:
      module: logic_devices.trend_history
      delay: 1                  # loop period (s); samples are taken on this tick
      archive_2: [cryo, magnet, microwave]   # Ben's archive_2 folders under the data root
      archiver_settings: configs/target_physical/archiver/settings.yaml   # the old files
      max_hold: 900             # s, longest an archived value is held when back-filling
      window: 21600             # s, default history length per group
      interval: 12              # s, default sample interval
      groups:
        MAG:
          time_unit: min
          sources:
            M1_TI: UNH:GEN:CRYO:MAG:M1_TI
        PRESS:
          sources:
            # the TPG 262 reads in its display unit (mbar, Torr or Pa, in
            # Pump_Unit): converted to Torr whatever the controller is set to
            Pump_Torr: {pv: UNH:GEN:CRYO:VAC:Pump_PI, unit_pv: UNH:GEN:CRYO:VAC:Pump_Unit,
                        to: Torr, egu: Torr}

Sums and a baseline
-------------------
A source with ``pvs`` (a list) is the sum of those PVs, times ``scale``: e.g.
the boil-off heat, (Roots L + R flow) x 59.5 mW/slm.  It is NaN while any of
them is.  It has a ``<KEY>_NOW`` read-back.  With ``baseline: true`` it also
gets:

    <GROUP>:<KEY>_BASE       aOut      the baseline (settable; NaN = none)
    <GROUP>:<KEY>_SET_BASE   boolOut   write 1: baseline = the value now
    <GROUP>:<KEY>_DELTA      aIn       value now - baseline
    <GROUP>:<KEY>_BASE_LINE  waveform  the baseline at every sample (a line to
                                       plot against TIME), NaN without one

The baseline is a number in this IOC only: no instrument is written, and it
is forgotten when the IOC restarts.

Vapour-pressure temperature (Elena Long, 2026-12-10)
----------------------------------------------------
A source with ``vapor: {hi_torr, hi_kelvin, lo_kelvin}`` is the He-4 vapour
temperature the Panopticon's readout shows: Manometer-Hi's above SWITCH_TORR
(its pressure, hi_torr), Manometer-Lo's below, the other gauge's when the picked
one has none (genesis_common.its90_helium.choose_vapor) -- live from the three
monitors and, in the back-fill, from their archives sample by sample.  It sits
on the fridge thermometry plots: where the thermometers meet it is the liquid.

Restart cache (Elena Long, 2026-12-09)
--------------------------------------
Groups whose sources the cryo archiver does not record (the fitter's P/Q, the
magnet supply) cannot be back-filled from its CSVs, so they used to start empty
after a restart.  A group with ``restart_cache: true`` instead keeps its own
window in ``<restart_cache_dir>/<GROUP>.npz``: rewritten in place every
CACHE_PERIOD seconds (one window, ~50 kB a group, never growing) and loaded at
start-up, samples older than the window dropped.  It is a display cache, not a
record: the master archiver keeps the full record of those PVs.  A relative
``restart_cache_dir`` lives under the Genesis data root; under simulated time
(time_pv) the cache is neither read nor written.

Units
-----
A source with ``unit_pv`` follows that text PV (e.g. the TPG 262's Pump_Unit)
and converts every sample to ``to``: live from the unit PV's monitor, and in
the back-fill from the unit PV's own archive (the unit in force at each
sample).  Until the unit is known the values are NaN: a number in an unknown
unit is not shown.

Back-fill from Ben's archive_2 (Elena Long, 2026-12-15)
-------------------------------------------------------
Since Ben's PR #6 the cryo stack's own archiver (logic_devices/archiver.py) no
longer runs: archive_2 is the only recorder (Ells).  ``archive_2: [cryo, ...]``
names its subsystem folders under the Genesis data root; each holds one wide
CSV per recorder start (``timestamp_utc`` in UTC ISO form, then one column per
PV), a row every save interval (60 s).  The back-fill reads those, and still the
old archiver's per-PV files (``archiver_settings``) for the days before the
switch; rows from both are merged by time.  A file last written before the
window is not opened.  Refilled stretches are one point a minute, held over
the 12 s grid (well inside ``max_hold``); live samples are at full rate.
"""

import csv
import math
import os
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import yaml
from softioc import builder

from genesis_common.its90_helium import SWITCH_TORR, choose_vapor
from genesis_common.upstream_base_device import BaseDevice

#: longest array served (float32: 8 kB, under the 16 kB CA default)
MAX_POINTS = 2000
TIME_UNITS = {"s": 1.0, "min": 60.0, "h": 3600.0}
#: a sample further than this many intervals after the previous one starts a new line
GAP_INTERVALS = 2.5
#: seconds between rewrites of a restart-cached group's file
CACHE_PERIOD = 60.0
ARCHIVE_TIME_FORMATS = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S")
NAN = float("nan")
#: reading in <unit> -> the shown unit (keys lower case)
UNIT_FACTORS = {
    "torr": {"torr": 1.0, "mbar": 0.750062, "hpa": 0.750062, "pa": 0.00750062, "micron": 1e-3},
    "mbar": {"mbar": 1.0, "hpa": 1.0, "torr": 1.333224, "pa": 0.01},
}


def unit_factor(unit, to: str) -> float:
    """Factor taking a reading in ``unit`` (text, e.g. 'mbar') to ``to``; NaN if unknown."""
    if unit is None or getattr(unit, 'ok', True) is False:
        return NAN
    return UNIT_FACTORS.get(str(to).strip().lower(), {}).get(str(unit).strip().lower(), NAN)


# --------------------------------------------------------------- archive files
def safe_pv_name(pv: str) -> str:
    """File-name form of a PV name, exactly as logic_devices.archiver writes it."""
    return pv.replace(':', '_').replace('/', '_')


def archive_file(archive_path, pv: str, day: date) -> Path:
    """The archiver's daily CSV of ``pv``: {safe_pv_name}_{YYYY-MM-DD}.csv."""
    return Path(archive_path) / f"{safe_pv_name(pv)}_{day:%Y-%m-%d}.csv"


def to_float(value) -> float:
    """A plottable float, or NaN (disconnected, text, inf)."""
    if value is None or getattr(value, 'ok', True) is False:
        return NAN
    try:
        v = float(value)
    except (TypeError, ValueError):
        return NAN
    return v if math.isfinite(v) else NAN


def parse_archive_time(text: str) -> float | None:
    """Epoch seconds of an archiver timestamp (naive local time), or None."""
    text = text.strip()
    for fmt in ARCHIVE_TIME_FORMATS:
        try:
            return datetime.strptime(text, fmt).timestamp()
        except ValueError:
            continue
    return None


def read_archive(archive_path, pv: str, t0: float, t1: float) -> tuple[np.ndarray, np.ndarray]:
    """Archived (times, values) of ``pv`` with t0 <= time <= t1, sorted by time.

    Missing files, a missing header, short or garbled rows are skipped; a value
    that is not a number becomes NaN (the archiver writes the disconnect object
    when a PV drops out)."""
    t, text = read_archive_text(archive_path, pv, t0, t1)
    return t, np.asarray([to_float(x) for x in text], dtype=float)


def _merged(parts) -> tuple[np.ndarray, list]:
    """(times, texts) pairs from several archives as one time-sorted pair."""
    parts = [(t, x) for t, x in parts if len(t)]
    if not parts:
        return np.empty(0), []
    t = np.concatenate([p[0] for p in parts])
    text = [v for p in parts for v in p[1]]
    order = np.argsort(t, kind='stable')
    return t[order], [text[i] for i in order]


def read_archive_text(archive_path, pv: str, t0: float, t1: float) -> tuple[np.ndarray, list]:
    """Archived (times, value texts) of ``pv``, as read_archive but not parsed.

    ``archive_path`` is the old archiver's folder, an Archive2, or a tuple of
    those (their rows merged by time)."""
    if isinstance(archive_path, Archive2):
        return archive_path.text(pv, t0, t1)
    if isinstance(archive_path, (tuple, list)):
        return _merged(read_archive_text(a, pv, t0, t1) for a in archive_path)
    times, values = [], []
    day = datetime.fromtimestamp(t0).date() - timedelta(days=1)     # rows near midnight
    last = datetime.fromtimestamp(t1).date()
    while day <= last:
        path = archive_file(archive_path, pv, day)
        day += timedelta(days=1)
        try:
            fh = open(path, newline='', encoding='utf-8', errors='replace')
        except OSError:
            continue
        with fh:
            for row in csv.reader(fh):
                if len(row) < 2:
                    continue
                t = parse_archive_time(row[0])
                if t is None or t < t0 or t > t1:
                    continue
                times.append(t)
                values.append(row[1])
    if not times:
        return np.empty(0), []
    t = np.asarray(times, dtype=float)
    order = np.argsort(t, kind='stable')
    return t[order], [values[i] for i in order]


def read_unit_archive(archive_path, pv: str, t0: float, t1: float) -> tuple[np.ndarray, list]:
    """Archived unit texts of ``pv`` for t0..t1, led by the last row before t0
    (a unit is written when it changes, so the one in force at t0 may be in an
    older day file).  Only files that exist are opened."""
    if isinstance(archive_path, Archive2):
        # every row repeats the unit: the last one in the day before t0 leads
        t, text = archive_path.text(pv, t0 - 86400.0, t1)
        before = np.flatnonzero(t < t0)
        start = int(before[-1]) if len(before) else 0
        return t[start:], text[start:]
    if isinstance(archive_path, (tuple, list)):
        return _merged(read_unit_archive(a, pv, t0, t1) for a in archive_path)
    t, text = read_archive_text(archive_path, pv, t0, t1)
    prefix = f"{safe_pv_name(pv)}_"
    first_day = datetime.fromtimestamp(t0).date()
    older = []
    try:
        for f in Path(archive_path).glob(f"{prefix}*.csv"):
            try:
                day = datetime.strptime(f.stem[len(prefix):], "%Y-%m-%d").date()
            except ValueError:
                continue
            if day <= first_day:
                older.append(day)
    except OSError:
        return t, text
    for day in sorted(older, reverse=True):
        start = datetime.combine(day, datetime.min.time()).timestamp()
        bt, btext = read_archive_text(archive_path, pv, start, min(t0, start + 86400.0))
        keep = [i for i, x in enumerate(bt) if x < t0]
        if keep:
            i = keep[-1]
            return np.concatenate(([bt[i]], t)), [btext[i]] + list(text)
    return t, text


def parse_archive_2_time(text: str) -> float | None:
    """Epoch seconds of an archive_2 timestamp (UTC ISO, '...Z'), or None."""
    try:
        stamp = datetime.fromisoformat(text.strip().replace('Z', '+00:00'))
    except ValueError:
        return None
    return stamp.timestamp() if stamp.tzinfo is not None else None


class Archive2:
    """Ben's archive_2 recordings (Elena Long, 2026-12-15): in each folder, one
    wide CSV per recorder start, ``timestamp_utc`` then one column per PV.

    Each file is read once per (t0, t1) window and only its rows in the window
    are kept; a file last modified before t0 has no rows there and is skipped."""

    def __init__(self, folders):
        self.folders = [Path(f) for f in folders]
        self._tables = {}

    def __str__(self):
        return "archive_2 (" + ", ".join(str(f) for f in self.folders) + ")"

    def _files(self, t0: float):
        for folder in self.folders:
            try:
                paths = sorted(folder.glob('*.csv'))
            except OSError:
                continue
            for path in paths:
                try:
                    if path.stat().st_mtime >= t0:
                        yield path
                except OSError:
                    continue

    def _table(self, path: Path, t0: float, t1: float):
        """(times, {pv: texts}) of the file's rows with t0 <= time <= t1."""
        key = (path, t0, t1)
        if key not in self._tables:
            times, columns = [], {}
            try:
                with open(path, newline='', encoding='utf-8', errors='replace') as fh:
                    reader = csv.reader(fh)
                    header = next(reader, [])
                    if header[:1] == ['timestamp_utc']:
                        names = header[1:]
                        columns = {pv: [] for pv in names}
                        for row in reader:
                            if len(row) != len(header):
                                continue                        # a row cut short
                            t = parse_archive_2_time(row[0])
                            if t is None or t < t0 or t > t1:
                                continue
                            times.append(t)
                            for pv, value in zip(names, row[1:]):
                                columns[pv].append(value)
            except OSError:
                times, columns = [], {}
            self._tables[key] = (np.asarray(times, dtype=float), columns)
        return self._tables[key]

    def text(self, pv: str, t0: float, t1: float) -> tuple[np.ndarray, list]:
        """(times, value texts) of ``pv`` from every file that records it, sorted
        by time; an empty cell (archive_2 writes nothing for a disconnected or
        non-finite value) is an empty text, which reads as NaN."""
        parts = []
        for path in self._files(t0):
            times, columns = self._table(path, t0, t1)
            if pv in columns and len(times):
                parts.append((times, columns[pv]))
        return _merged(parts)


def hold_at(row_t: np.ndarray, row_v: np.ndarray, grid: np.ndarray, max_hold: float) -> np.ndarray:
    """Sample-and-hold: at each grid time, the last row at or before it, unless
    that row is older than ``max_hold`` (then NaN)."""
    out = np.full(len(grid), np.nan)
    if not len(row_t):
        return out
    idx = np.searchsorted(row_t, grid, side='right') - 1
    ok = idx >= 0
    age = np.where(ok, grid - row_t[np.clip(idx, 0, None)], np.inf)
    ok &= age <= max_hold
    out[ok] = row_v[idx[ok]]
    return out


def vapor_column(hi_torr: np.ndarray, hi_kelvin: np.ndarray, lo_kelvin: np.ndarray) -> np.ndarray:
    """choose_vapor, sample by sample: Manometer-Hi's temperature where its
    pressure is above SWITCH_TORR, Manometer-Lo's elsewhere, the other one where
    the picked one is NaN."""
    above = np.nan_to_num(hi_torr, nan=-np.inf) > SWITCH_TORR
    first = np.where(above, hi_kelvin, lo_kelvin)
    second = np.where(above, lo_kelvin, hi_kelvin)
    return np.where(np.isfinite(first), first, np.where(np.isfinite(second), second, np.nan))


def archiver_archive_path(settings_file) -> Path | None:
    """archive_path of the archiver configured in ``settings_file`` (an archiver
    settings.yaml), or None if it cannot be read."""
    try:
        with open(settings_file, encoding='utf-8') as fh:
            config = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError):
        return None
    for key, block in config.items():
        if key == 'general' or not isinstance(block, dict):
            continue
        if str(block.get('module', '')).endswith('archiver') or key == 'archiver':
            # resolved exactly as the archiver resolves it (relative paths live
            # under the Genesis data root, archive/data_paths.py)
            requested = block.get('archive_path', 'archive/data')
            try:
                from archive.data_paths import legacy_archive_path
            except ImportError:
                return Path(requested)
            return Path(legacy_archive_path(requested))
    return None


def resolve_cache_dir(requested) -> Path:
    """The restart cache's folder: an absolute path as given, a relative one under
    the Genesis data root (archive/data_paths.py), like the archiver's paths."""
    path = Path(requested)
    if path.is_absolute():
        return path
    try:
        from archive.data_paths import data_root
    except ImportError:
        return path
    return data_root() / path


# ---------------------------------------------------------------- the buffers
class RingBuffer:
    """Fixed-capacity buffer of (time, one value per source) samples."""

    def __init__(self, n_sources: int, capacity: int):
        self.capacity = int(capacity)
        self._t = np.full(self.capacity, np.nan)
        self._v = np.full((n_sources, self.capacity), np.nan)
        self._next = 0
        self.count = 0

    def append(self, t: float, values) -> None:
        i = self._next
        self._t[i] = t
        self._v[:, i] = values
        self._next = (i + 1) % self.capacity
        self.count = min(self.count + 1, self.capacity)

    def last_time(self) -> float:
        return NAN if not self.count else float(self._t[(self._next - 1) % self.capacity])

    def drop_after(self, t: float) -> int:
        """Forget samples newer than ``t`` (the clock stepped back).  Returns how many."""
        dropped = 0
        while self.count and self.last_time() > t:
            self._next = (self._next - 1) % self.capacity
            self._t[self._next] = np.nan
            self._v[:, self._next] = np.nan
            self.count -= 1
            dropped += 1
        return dropped

    def ordered(self) -> tuple[np.ndarray, np.ndarray]:
        """(times, values[source, sample]), oldest first, only the filled part."""
        idx = (np.arange(self.count) + self._next - self.count) % self.capacity
        return self._t[idx], self._v[:, idx]


@dataclass
class Source:
    key: str                    # record name inside the group, e.g. M1_TI
    pv: str                     # the source PV (for a sum: its parts joined by ' + ')
    scale: float = 1.0
    egu: str = ''
    unit_pv: str = ''           # text PV naming the source's unit (converted to ``to``)
    to: str = ''
    parts: tuple = ()           # a sum: these PVs added, then times scale
    baseline: bool = False      # serve a settable baseline and the change from it
    vapor: bool = False         # parts are (hi_torr, hi_kelvin, lo_kelvin): choose_vapor, not a sum

    @property
    def monitored(self) -> tuple:
        """The PVs this source reads."""
        return self.parts or (self.pv,)

    @property
    def has_now(self) -> bool:
        """Does it serve a <KEY>_NOW read-back?"""
        return bool(self.unit_pv or self.parts)


@dataclass
class Group:
    name: str
    sources: list
    window: float = 21600.0
    interval: float = 12.0
    time_unit: str = 'min'
    buffer: RingBuffer = None
    latest: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)          # latest value before the unit factor
    factor: dict = field(default_factory=dict)       # current unit factor per source
    next_due: float = 0.0
    #: publish readings <= 0 as gaps (NaN): a log-scale plot can then autoscale
    #: (Phoebus's log autoscale breaks on a 0; Elena Long, 2026-10-24)
    positive_only: bool = False
    #: mark a late sample with a NaN gap (off under simulated time, where each
    #: tick may jump many intervals)
    mark_gaps: bool = True
    part_raw: dict = field(default_factory=dict)     # a sum's latest value per part
    base: dict = field(default_factory=dict)         # baselines (sources with baseline)
    #: keep this group's window in a small file across restarts (not in the cryo archive)
    restart_cache: bool = False

    def __post_init__(self):
        if self.time_unit not in TIME_UNITS:
            raise ValueError(f"group {self.name}: time_unit must be one of {sorted(TIME_UNITS)}")
        if self.interval <= 0 or self.window <= 0:
            raise ValueError(f"group {self.name}: window and interval must be positive")
        if self.window / self.interval > MAX_POINTS:
            # keep the window, coarsen the sampling
            self.interval = self.window / MAX_POINTS
            print(f"Trend history: group {self.name} interval raised to {self.interval:g} s "
                  f"({MAX_POINTS} points max)")
        self.buffer = RingBuffer(len(self.sources), math.ceil(self.window / self.interval))
        self.latest = {s.key: NAN for s in self.sources}
        self.raw = {s.key: NAN for s in self.sources}
        self.factor = {s.key: (NAN if s.unit_pv else 1.0) for s in self.sources}
        self.part_raw = {s.key: [NAN] * len(s.parts) for s in self.sources if s.parts}
        self.base = {s.key: NAN for s in self.sources if s.baseline}

    @property
    def unit_seconds(self) -> float:
        return TIME_UNITS[self.time_unit]

    def update(self, key: str, value, part: int | None = None) -> None:
        """A monitor update (or disconnect) of one source (of a sum: of its part ``part``)."""
        src = next(s for s in self.sources if s.key == key)
        if src.parts:
            self.part_raw[key][part] = to_float(value)
            self._sum(src)
            return
        self.raw[key] = to_float(value) * src.scale
        self.latest[key] = self.raw[key] * self.factor[key]

    def _sum(self, src) -> None:
        """A sum's value from its parts' latest values: NaN while any part is.
        A vapour source: the temperature choose_vapor picks from its parts."""
        values = self.part_raw[src.key]
        if src.vapor:
            total = choose_vapor(*values)[0] * src.scale
        else:
            total = sum(values) * src.scale if all(math.isfinite(v) for v in values) else NAN
        self.raw[src.key] = self.latest[src.key] = total

    def set_base(self, key: str, value) -> None:
        """Set a baseline (NaN or None clears it)."""
        self.base[key] = to_float(value)

    def set_base_now(self, key: str) -> float:
        """Baseline = the latest value; returns it."""
        self.base[key] = self.latest[key]
        return self.base[key]

    def delta(self, key: str) -> float:
        """Latest value minus the baseline (NaN without one)."""
        return self.latest[key] - self.base[key]

    def set_unit(self, unit_pv: str, unit) -> None:
        """The unit PV ``unit_pv`` now reads ``unit``: re-convert its sources."""
        for s in self.sources:
            if s.unit_pv == unit_pv:
                self.factor[s.key] = unit_factor(unit, s.to)
                self.latest[s.key] = self.raw[s.key] * self.factor[s.key]

    def sample(self, now: float) -> None:
        """Append the current value of every source at ``now``."""
        last = self.buffer.last_time()
        if not math.isnan(last):
            if now < last:                                      # clock stepped back
                self.buffer.drop_after(now)
                last = self.buffer.last_time()
            if (self.mark_gaps and not math.isnan(last)
                    and now - last > GAP_INTERVALS * self.interval):
                self.buffer.append(last + self.interval, [NAN] * len(self.sources))
        self.buffer.append(now, [self.latest[s.key] for s in self.sources])

    def due(self, now: float) -> bool:
        if now < self.next_due - self.interval:                 # clock stepped back
            self.next_due = now
        if now < self.next_due:
            return False
        # next sample one interval on; after a stall, re-phase on now
        self.next_due = (self.next_due + self.interval
                         if now - self.next_due < self.interval else now + self.interval)
        return True

    def backfill(self, archive_path, now: float, max_hold: float) -> int:
        """Fill the buffer from the archiver's CSVs for the window before ``now``.
        Returns the number of samples loaded (leading samples with no data at
        all are skipped)."""
        n = self.buffer.capacity - 1                            # leave the newest slot for 'now'
        grid = now - self.interval * np.arange(n, 0, -1, dtype=float)
        columns = []
        for s in self.sources:
            if s.parts:
                held = []
                for i, pv in enumerate(s.parts):
                    row_t, row_v = read_archive(archive_path, pv, now - self.window - max_hold, now)
                    held.append(hold_at(row_t, row_v, grid, max_hold))
                    if len(row_v) and not math.isnan(row_v[-1]) and now - row_t[-1] <= max_hold:
                        self.part_raw[s.key][i] = row_v[-1]     # until the monitor's first update
                columns.append((vapor_column(*held) if s.vapor else np.sum(held, axis=0)) * s.scale)
                self._sum(s)
                continue
            row_t, row_v = read_archive(archive_path, s.pv, now - self.window - max_hold, now)
            factor = np.ones(len(grid))
            last_factor = 1.0
            if s.unit_pv:
                # the unit in force at each sample (written on change, held indefinitely)
                ut, utext = read_unit_archive(archive_path, s.unit_pv, now - self.window - max_hold, now)
                codes = np.asarray([unit_factor(u, s.to) for u in utext], dtype=float)
                factor = hold_at(ut, codes, grid, math.inf) if len(ut) else np.full(len(grid), np.nan)
                last_factor = float(codes[-1]) if len(codes) else NAN
            columns.append(hold_at(row_t, row_v, grid, max_hold) * s.scale * factor)
            if len(row_v) and not math.isnan(row_v[-1]) and now - row_t[-1] <= max_hold:
                self.raw[s.key] = row_v[-1] * s.scale           # until the monitor's first update
                if s.unit_pv and math.isnan(self.factor[s.key]):
                    self.factor[s.key] = last_factor
                self.latest[s.key] = self.raw[s.key] * self.factor[s.key]
        values = np.vstack(columns) if columns else np.empty((0, n))
        have = np.flatnonzero(~np.all(np.isnan(values), axis=0))
        if not len(have):
            return 0
        for i in range(have[0], n):
            self.buffer.append(float(grid[i]), values[:, i])
        return n - int(have[0])

    # ------------------------------------------------------------ restart cache
    def save_cache(self, path) -> None:
        """Write this group's buffer to ``path`` (.npz), replacing the previous copy
        atomically: one window, never more."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        t, v = self.buffer.ordered()
        tmp = path.with_name(path.name + '.part')
        with open(tmp, 'wb') as fh:
            np.savez(fh, times=np.asarray(t, dtype=float), values=np.asarray(v, dtype=np.float32),
                     keys=np.asarray([s.key for s in self.sources]),
                     window=self.window, interval=self.interval)
        os.replace(tmp, path)

    def load_cache(self, path, now: float) -> int:
        """Samples from ``path`` within the window before ``now``, if the file has
        these sources; returns the number loaded.  A missing or foreign file loads
        nothing.  The time since the last cached sample shows as a gap."""
        try:
            with np.load(path, allow_pickle=False) as z:
                keys = [str(k) for k in z['keys']]
                times, values = np.asarray(z['times'], float), np.asarray(z['values'], float)
        except (OSError, KeyError, ValueError):
            return 0
        if keys != [s.key for s in self.sources] or values.shape != (len(keys), times.size):
            return 0
        keep = np.flatnonzero((times > now - self.window) & (times <= now))
        for i in keep:
            self.buffer.append(float(times[i]), values[:, i])
        return int(keep.size)

    def base_line(self, key: str) -> np.ndarray:
        """The baseline at every sample slot (float32, NaN without one)."""
        return np.full(self.buffer.capacity, self.base[key], dtype=np.float32)

    def arrays(self, t_ref: float) -> tuple[np.ndarray, list]:
        """(TIME, [values per source]) as float32 arrays of the buffer's full
        capacity, oldest first, the unfilled slots first with NaN values."""
        cap = self.buffer.capacity
        t, v = self.buffer.ordered()
        pad = cap - len(t)
        oldest = t[0] if len(t) else t_ref
        times = np.empty(cap)
        times[pad:] = t
        times[:pad] = oldest - self.interval * np.arange(pad, 0, -1)
        rel = ((times - t_ref) / self.unit_seconds).astype(np.float32)
        out = []
        for i in range(len(self.sources)):
            col = np.full(cap, np.nan, dtype=np.float32)
            col[pad:] = v[i]
            if self.positive_only:
                col[col <= 0] = np.nan
            out.append(col)
        return rel, out


def parse_groups(settings: dict) -> list:
    """Groups from the settings: defaults window/interval/time_unit, per-group
    overrides; a source is 'KEY: PV', 'KEY: {pv, scale, egu, unit_pv, to}' or
    a sum, 'KEY: {pvs: [PV, ...], scale, egu, baseline}'."""
    window = float(settings.get('window', 21600))
    interval = float(settings.get('interval', 12))
    unit = settings.get('time_unit', 'min')
    groups = []
    for name, spec in (settings.get('groups') or {}).items():
        spec = spec or {}
        sources = []
        for key, src in (spec.get('sources') or {}).items():
            if isinstance(src, dict) and src.get('vapor'):
                v = src['vapor']
                parts = tuple(str(v[k]) for k in ('hi_torr', 'hi_kelvin', 'lo_kelvin'))
                if src.get('pv') or src.get('pvs') or src.get('unit_pv') or src.get('baseline'):
                    raise ValueError(f"trend history {name}:{key}: a vapour source takes only vapor, scale, egu")
                sources.append(Source(str(key), 'vapour T of ' + ', '.join(parts),
                                      float(src.get('scale', 1.0)), str(src.get('egu', '')),
                                      parts=parts, vapor=True))
                continue
            if isinstance(src, dict):
                if bool(src.get('unit_pv')) != bool(src.get('to')):
                    raise ValueError(f"trend history {name}:{key}: unit_pv and to go together")
                parts = tuple(str(p) for p in (src.get('pvs') or ()))
                if parts and (src.get('pv') or src.get('unit_pv')):
                    raise ValueError(f"trend history {name}:{key}: a sum (pvs) takes no pv or unit_pv")
                if src.get('baseline') and not parts:
                    raise ValueError(f"trend history {name}:{key}: baseline is for sums (pvs)")
                sources.append(Source(str(key), ' + '.join(parts) if parts else str(src['pv']),
                                      float(src.get('scale', 1.0)),
                                      str(src.get('egu', '')), str(src.get('unit_pv') or ''),
                                      str(src.get('to') or ''), parts, bool(src.get('baseline'))))
            else:
                sources.append(Source(str(key), str(src)))
        if not sources:
            raise ValueError(f"trend history group {name} has no sources")
        groups.append(Group(str(name), sources, float(spec.get('window', window)),
                            float(spec.get('interval', interval)), spec.get('time_unit', unit),
                            positive_only=bool(spec.get('positive_only', False)),
                            restart_cache=bool(spec.get('restart_cache', False))))
    return groups


def published_pvs(prefix: str, settings: dict) -> dict:
    """{history PV: source PV or None} for every PV this IOC serves (no MAN: heartbeat)."""
    out = {f"{prefix}:{r}": None for r in ('Hist_Status', 'Hist_Sources', 'Hist_Connected',
                                           'Hist_Backfilled')}
    for g in parse_groups(settings):
        out[f"{prefix}:{g.name}:TIME"] = None
        out[f"{prefix}:{g.name}:T_REF"] = None
        out.update({f"{prefix}:{g.name}:{s.key}": s.pv for s in g.sources})
        out.update({f"{prefix}:{g.name}:{s.key}_NOW": s.pv for s in g.sources if s.has_now})
        for s in g.sources:
            if s.baseline:
                out.update({f"{prefix}:{g.name}:{s.key}_{r}": None
                            for r in ('BASE', 'SET_BASE', 'DELTA', 'BASE_LINE')})
    return out


def monitored_pvs(groups) -> set:
    """Every source PV the groups read (a sum's parts counted once each)."""
    return {pv for g in groups for s in g.sources for pv in s.monitored}


# --------------------------------------------------------------------- device
class Device(BaseDevice):
    """Trend history: monitors the sources, samples them, serves the arrays."""

    def __init__(self, device_name, settings):
        self.groups = parse_groups(settings)
        self.max_hold = float(settings.get('max_hold', 900))
        if settings.get('archive_path'):
            # one explicit folder of the old archiver's files (tests, tools)
            self.archive_path = Path(settings['archive_path'])
        else:
            archives = []
            if settings.get('archive_2'):
                # Ben's archive_2, the only recorder since PR #6 (Elena Long, 2026-12-15)
                archives.append(Archive2(resolve_cache_dir(s) for s in settings['archive_2']))
            if settings.get('archiver_settings'):
                # the old cryo archiver's files, for the days before the switch
                legacy = archiver_archive_path(settings['archiver_settings'])
                if legacy is None:
                    print(f"Trend history: cannot read {settings['archiver_settings']}")
                else:
                    archives.append(legacy)
            self.archive_path = (None if not archives else archives[0]
                                 if len(archives) == 1 else tuple(archives))
            if self.archive_path is None:
                print("Trend history: no archive configured; no back-fill")
        self.clock = time.time
        #: simulated time: "now" from this PV (the cool-down simulator's clock)
        self.time_pv = str(settings.get('time_pv') or '')
        self._sim_now = NAN
        if self.time_pv:
            self.clock = lambda: self._sim_now
            for g in self.groups:
                g.mark_gaps = False
        self.monitors = []
        self.connected = set()
        self._started = False
        self.backfilled = 0
        #: restart cache of the groups with restart_cache (never under simulated time)
        self.cache_dir = None
        if settings.get('restart_cache_dir') and not self.time_pv:
            self.cache_dir = resolve_cache_dir(settings['restart_cache_dir'])
        self._cache_saved = -math.inf
        super().__init__(device_name, settings)
        if settings.get('backfill', True) and self.archive_path is not None and not self.time_pv:
            self.backfill()
        elif self.cache_dir is not None:
            self.load_caches()

    def _create_pvs(self):
        self.pvs['Hist_Status'] = builder.mbbIn('Hist_Status', 'Starting', 'Running', 'Error')
        self.pvs['Hist_Sources'] = builder.longIn('Hist_Sources')
        self.pvs['Hist_Connected'] = builder.longIn('Hist_Connected')
        self.pvs['Hist_Backfilled'] = builder.longIn('Hist_Backfilled')
        t0 = self.clock()
        for g in self.groups:
            rel, cols = g.arrays(t0 if math.isfinite(t0) else 0.0)
            self.pvs[f'{g.name}:TIME'] = builder.WaveformIn(
                f'{g.name}:TIME', initial_value=rel, EGU=g.time_unit,
                DESC=f'{g.name} sample time rel. to T_REF')
            self.pvs[f'{g.name}:T_REF'] = builder.aIn(
                f'{g.name}:T_REF', initial_value=0.0, EGU='s', PREC=3,
                DESC=f'{g.name} epoch of TIME = 0')
            for s, col in zip(g.sources, cols):
                self.pvs[f'{g.name}:{s.key}'] = builder.WaveformIn(
                    f'{g.name}:{s.key}', initial_value=col, EGU=s.egu[:15],
                    DESC=f'History of {s.pv}'[:40])
                if s.has_now:
                    self.pvs[f'{g.name}:{s.key}_NOW'] = builder.aIn(
                        f'{g.name}:{s.key}_NOW', initial_value=NAN, EGU=s.egu[:15], PREC=4,
                        DESC=(f'{s.pv} in {s.to}' if s.unit_pv else f'{s.key} now')[:40])
                if s.baseline:
                    self._create_baseline_pvs(g, s)
        self.pvs['Hist_Status'].set(0)
        self.pvs['Hist_Sources'].set(len(monitored_pvs(self.groups)))
        self.pvs['Hist_Connected'].set(0)
        self.pvs['Hist_Backfilled'].set(0)

    def _create_baseline_pvs(self, g, s):
        name = f'{g.name}:{s.key}'

        def set_base(value):
            g.set_base(s.key, value)
            self.publish_base(g, s)

        def set_base_now(value):
            if value:
                self.pvs[f'{name}_BASE'].set(g.set_base_now(s.key), process=False)
                self.publish_base(g, s)

        self.pvs[f'{name}_BASE'] = builder.aOut(
            f'{name}_BASE', initial_value=NAN, EGU=s.egu[:15], PREC=1,
            DESC=f'{s.key} baseline'[:40], on_update=set_base)
        self.pvs[f'{name}_SET_BASE'] = builder.boolOut(
            f'{name}_SET_BASE', ZNAM='', ONAM='Set', always_update=True,
            DESC=f'{s.key} baseline = now'[:40], on_update=set_base_now)
        self.pvs[f'{name}_DELTA'] = builder.aIn(
            f'{name}_DELTA', initial_value=NAN, EGU=s.egu[:15], PREC=1,
            DESC=f'{s.key} now - baseline'[:40])
        self.pvs[f'{name}_BASE_LINE'] = builder.WaveformIn(
            f'{name}_BASE_LINE', initial_value=g.base_line(s.key), EGU=s.egu[:15],
            DESC=f'{s.key} baseline, per sample'[:40])

    def publish_base(self, group, source):
        name = f'{group.name}:{source.key}'
        self.pvs[f'{name}_DELTA'].set(group.delta(source.key))
        self.pvs[f'{name}_BASE_LINE'].set(group.base_line(source.key))

    def _create_connection(self):
        """No instrument: the sources are monitored over Channel Access."""
        return None

    # ------------------------------------------------------------ back-fill
    def backfill(self):
        now = self.clock()
        total = 0
        for g in self.groups:
            try:
                if g.restart_cache:
                    total += self._load_cache(g, now)       # not in the archive: its own cache
                else:
                    total += g.backfill(self.archive_path, now, self.max_hold)
            except Exception as e:  # noqa: BLE001 - a bad archive must not stop the IOC
                print(f"Trend history: back-fill of {g.name} failed: {e}")
            g.next_due = now                                    # first live sample at once
            self.publish(g, now)
        self.backfilled = total
        self.pvs['Hist_Backfilled'].set(total)
        source = (" and ".join(str(a) for a in self.archive_path)
                  if isinstance(self.archive_path, tuple) else self.archive_path)
        print(f"Trend history: back-filled {total} samples from {source}"
              + (f" and the restart cache {self.cache_dir}" if self.cache_dir else ""))

    def load_caches(self):
        """Only the restart caches (back-fill off)."""
        now = self.clock()
        total = 0
        for g in self.groups:
            if g.restart_cache:
                try:
                    total += self._load_cache(g, now)
                except Exception as e:  # noqa: BLE001
                    print(f"Trend history: restart cache of {g.name} not loaded: {e}")
                g.next_due = now
                self.publish(g, now)
        self.backfilled = total
        self.pvs['Hist_Backfilled'].set(total)

    def _load_cache(self, group, now) -> int:
        if self.cache_dir is None:
            return 0
        return group.load_cache(self.cache_dir / f'{group.name}.npz', now)

    def save_caches(self, now) -> None:
        """Rewrite the restart-cached groups' files, every CACHE_PERIOD seconds."""
        if self.cache_dir is None or now - self._cache_saved < CACHE_PERIOD:
            return
        self._cache_saved = now
        for g in self.groups:
            if g.restart_cache:
                try:
                    g.save_cache(self.cache_dir / f'{g.name}.npz')
                except Exception as e:  # noqa: BLE001 - the plots must keep running
                    print(f"Trend history: restart cache of {g.name} not saved: {e}")

    # ------------------------------------------------------------- monitors
    def _start_monitors(self):
        import aioca
        for g in self.groups:
            for s in g.sources:
                for i, pv in enumerate(s.monitored):
                    try:
                        self.monitors.append(aioca.camonitor(
                            pv, self._callback(g, s, i if s.parts else None, pv), notify_disconnect=True))
                    except Exception as e:  # noqa: BLE001
                        print(f"Trend history: cannot monitor {pv}: {e}")
        if self.time_pv:
            try:
                self.monitors.append(aioca.camonitor(self.time_pv, self._time_callback))
            except Exception as e:  # noqa: BLE001
                print(f"Trend history: cannot monitor {self.time_pv}: {e}")
        for unit_pv in sorted({s.unit_pv for g in self.groups for s in g.sources if s.unit_pv}):
            try:
                self.monitors.append(aioca.camonitor(
                    unit_pv, self._unit_callback(unit_pv), notify_disconnect=True))
            except Exception as e:  # noqa: BLE001
                print(f"Trend history: cannot monitor {unit_pv}: {e}")
        self._started = True
        print(f"Trend history: monitoring {len(monitored_pvs(self.groups))} PVs")

    def _callback(self, group, source, part=None, pv=None):
        def callback(value):
            group.update(source.key, value, part)
            ok = getattr(value, 'ok', True) is not False
            (self.connected.add if ok else self.connected.discard)(pv or source.pv)
        return callback

    def _time_callback(self, value):
        self._sim_now = to_float(value)

    def _unit_callback(self, unit_pv):
        def callback(value):
            for g in self.groups:
                g.set_unit(unit_pv, value)
        return callback

    # ----------------------------------------------------------------- loop
    def publish_now(self, group):
        for s in group.sources:
            if s.has_now:
                self.pvs[f'{group.name}:{s.key}_NOW'].set(group.latest[s.key])
            if s.baseline:
                self.pvs[f'{group.name}:{s.key}_DELTA'].set(group.delta(s.key))

    def publish(self, group, t_ref):
        rel, cols = group.arrays(t_ref)
        self.pvs[f'{group.name}:TIME'].set(rel)
        for s, col in zip(group.sources, cols):
            self.pvs[f'{group.name}:{s.key}'].set(col)
            if s.baseline:
                self.pvs[f'{group.name}:{s.key}_BASE_LINE'].set(group.base_line(s.key))
        self.pvs[f'{group.name}:T_REF'].set(t_ref)

    async def do_reads(self):
        try:
            if not self._started:
                self._start_monitors()
            now = self.clock()
            if not math.isfinite(now):                          # simulated time not known yet
                self.pvs['Hist_Connected'].set(len(self.connected))
                return True
            for g in self.groups:
                if g.due(now):
                    g.sample(now)
                    self.publish(g, now)
                self.publish_now(g)
            self.save_caches(now)
            self.pvs['Hist_Connected'].set(len(self.connected))
            self.pvs['Hist_Status'].set(1)
            return True
        except Exception as e:  # noqa: BLE001
            print(f"Trend history error: {e}")
            self.pvs['Hist_Status'].set(2)
            return False
