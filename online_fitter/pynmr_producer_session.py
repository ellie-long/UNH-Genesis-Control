"""Local PID-bound PyNMR commissioning authorization.

This is not cryptographic production authentication.
"""

import os
from pathlib import Path

PID_ENV = "GENESIS_PYNMR_PRODUCER_PID"
START_ENV = "GENESIS_PYNMR_PRODUCER_START_TICKS"

# Where the PyNMR producer must run from (Issue #7, Elena Long 2026-12-16).
# These used to be fixed /home/utsav paths; the lab account is now
# sliferlab, and every project lives in the home folder of whoever runs it.
# The fitter and PyNMR run as the same user (checked below), so ~ is
# PyNMR's home too.  Same settings as start_cooldown/common.sh:
#   PYNMR_DIR        PyNMR's folder (default ~/jlab_pynmr)
#   PYNMR_CONDA_ENV  PyNMR's conda env (default: pynmr312 or pynmr)
#   PYNMR_PYTHON     exact interpreter, if PyNMR is not run from a conda env
DEFAULT_CONDA_ENVS = ("pynmr312", "pynmr")


def expected_cwd():
    """PyNMR's working folder: $PYNMR_DIR, else ~/jlab_pynmr."""
    folder = os.environ.get("PYNMR_DIR")
    return Path(folder).expanduser() if folder else Path.home() / "jlab_pynmr"


def exe_allowed(exe):
    """True if ``exe`` (the resolved /proc/<pid>/exe) is PyNMR's Python:
    $PYNMR_PYTHON exactly when set, else a python in a conda env named
    $PYNMR_CONDA_ENV (or pynmr312 / pynmr) under the user's home, for any
    conda install (miniforge3, miniconda3, anaconda3 ...)."""
    exe = Path(exe)
    pinned = os.environ.get("PYNMR_PYTHON")
    if pinned:
        return exe == Path(pinned).expanduser().resolve()
    env = os.environ.get("PYNMR_CONDA_ENV")
    names = (env,) if env else DEFAULT_CONDA_ENVS
    bin_dir = exe.parent
    return (
        exe.name.startswith("python")
        and bin_dir.name == "bin"
        and bin_dir.parent.name in names
        and bin_dir.parent.parent.name == "envs"
        and Path.home().resolve() in exe.parents
    )


def process_start_ticks(pid):
    data = Path(f"/proc/{int(pid)}/stat").read_text()
    end = data.rfind(")")
    if end < 0:
        raise ValueError("Malformed process stat")
    return int(data[end + 1:].split()[19])


class PinnedPyNMRProducer:
    def __init__(self, pid, start_ticks):
        self.pid = int(pid)
        self.start_ticks = int(start_ticks)
        if self.pid <= 1 or self.start_ticks <= 0:
            raise ValueError("Invalid producer identity")

    @classmethod
    def from_environment(cls):
        pid = os.environ.get(PID_ENV)
        ticks = os.environ.get(START_ENV)

        if pid is None and ticks is None:
            return None
        if not pid or not ticks:
            raise ValueError(
                "Both PyNMR PID and start ticks required"
            )
        return cls(pid, ticks)

    def matches_process(self):
        try:
            proc = Path("/proc") / str(self.pid)

            if proc.stat().st_uid != os.getuid():
                return False
            if process_start_ticks(self.pid) != self.start_ticks:
                return False
            if (
                (proc / "cwd").resolve()
                != expected_cwd().resolve()
            ):
                return False
            if not exe_allowed((proc / "exe").resolve()):
                return False

            argv = [
                s.decode("utf-8")
                for s in (
                    proc / "cmdline"
                ).read_bytes().split(b"\x00")
                if s
            ]

            if not any(
                x == "pynmr_main.py"
                or x.endswith("/pynmr_main.py")
                for x in argv
            ):
                return False

            if "-p" not in argv:
                return False

            index = argv.index("-p")
            return (
                index + 1 < len(argv)
                and argv[index + 1] == "Deuteron"
            )

        except (
            OSError, ValueError, IndexError, UnicodeError
        ):
            return False

    def peer_allowed(self, pid, uid, gid):
        return (
            type(pid) is int
            and type(uid) is int
            and pid == self.pid
            and uid == os.getuid()
            and self.matches_process()
        )
