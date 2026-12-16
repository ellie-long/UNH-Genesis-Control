"""Keep every Update Constants calibration on disk; reload the newest at start.

Elena Long (2026-12-09): a Genesis restart lost the fitter's calibration (back to the
material preset until someone ran Update Constants again).  Each successful Update
Constants now writes one small JSON file (engine.export_constants(): the full-fit
parameters, CC, the averaged line and its frequency window, ~10-20 kB), and the fitter
reloads the newest one for its material when it starts.

Files are never overwritten or deleted: one per Update Constants, named by its UTC time,
so the calibration history is kept like every other Genesis record.  The folder is
passed explicitly (``--constants-dir``, by the live start scripts only), so simulated
and test fitters never read or write the lab's calibration.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

FORMAT = "online_fitter_constants"
VERSION = 1
PREFIX = "fitter_constants_"


def default_dir() -> Path:
    """<Genesis data root>/archive/events/ssrf/fitter_constants (archive/data_paths)."""
    from archive.data_paths import archive_root
    return archive_root() / "events" / "ssrf" / "fitter_constants"


def save(directory, payload: dict, summary: dict | None = None, now: float | None = None) -> Path:
    """Write one calibration file; never replaces an existing one.

    Args:
        directory: folder (created if missing).
        payload: engine.export_constants() (must not be None).
        summary: the Update Constants result (P, Q, r, CC, ...) kept for reference only.
        now: UNIX time of the fit (default: now).
    Returns: the file written.
    """
    if payload is None:
        raise ValueError("nothing calibrated: export_constants() returned None")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    now = time.time() if now is None else float(now)
    stamp = datetime.fromtimestamp(now, timezone.utc)
    doc = {
        "format": FORMAT,
        "version": VERSION,
        "fitted_utc": stamp.isoformat(timespec="seconds"),
        "fitted_local": datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds"),
        "reference": {k: v for k, v in (summary or {}).items() if k != "params"},
        "constants": payload,
    }
    base = PREFIX + stamp.strftime("%Y%m%dT%H%M%SZ")
    path = directory / f"{base}.json"
    n = 1
    while path.exists():                                  # never overwrite
        path = directory / f"{base}_{n}.json"
        n += 1
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps(doc, indent=1, default=_plain) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def fitted_time(doc):
    """The UNIX time a saved calibration was fitted (its fitted_utc), or None."""
    try:
        return datetime.fromisoformat(str(doc["fitted_utc"])).timestamp()
    except (KeyError, TypeError, ValueError):
        return None


def _plain(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return str(value)


def newest(directory, material: str | None = None):
    """The newest readable calibration file, optionally for one material.

    Returns (path, doc) or (None, None).  Unreadable or foreign files are skipped."""
    directory = Path(directory)
    if not directory.is_dir():
        return None, None
    for path in sorted(directory.glob(PREFIX + "*.json"), reverse=True):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict) or doc.get("format") != FORMAT:
            continue
        constants = doc.get("constants")
        if not isinstance(constants, dict):
            continue
        if material is not None and constants.get("material") != material:
            continue
        return path, doc
    return None, None
