"""Tests for commissioning-only producer authorization."""

import os
import pytest

from online_fitter.pynmr_producer_session import (
    PinnedPyNMRProducer,
)


def test_default_disabled(monkeypatch):
    monkeypatch.delenv(
        "GENESIS_PYNMR_PRODUCER_PID", raising=False
    )
    monkeypatch.delenv(
        "GENESIS_PYNMR_PRODUCER_START_TICKS", raising=False
    )
    assert PinnedPyNMRProducer.from_environment() is None


@pytest.mark.parametrize("missing", [
    "GENESIS_PYNMR_PRODUCER_PID",
    "GENESIS_PYNMR_PRODUCER_START_TICKS",
])
def test_incomplete_configuration_rejected(monkeypatch, missing):
    monkeypatch.setenv(
        "GENESIS_PYNMR_PRODUCER_PID", "12345"
    )
    monkeypatch.setenv(
        "GENESIS_PYNMR_PRODUCER_START_TICKS", "67890"
    )
    monkeypatch.delenv(missing)

    with pytest.raises(ValueError):
        PinnedPyNMRProducer.from_environment()


def test_stale_pid_rejected():
    session = PinnedPyNMRProducer(999999999, 1)
    assert not session.matches_process()


def test_peer_mismatch_rejected(monkeypatch):
    session = PinnedPyNMRProducer(os.getpid(), 1)
    monkeypatch.setattr(
        session, "matches_process", lambda: True
    )

    assert session.peer_allowed(
        os.getpid(), os.getuid(), os.getgid()
    )
    assert not session.peer_allowed(
        os.getpid() + 1, os.getuid(), os.getgid()
    )
    assert not session.peer_allowed(
        os.getpid(), os.getuid() + 1, os.getgid()
    )


# --- Issue #7 (Elena Long, 2026-12-16): no /home/utsav paths -----------------

import subprocess
import sys
import time
from pathlib import Path

from online_fitter import pynmr_producer_session as ps

SETTINGS = ("PYNMR_DIR", "PYNMR_CONDA_ENV", "PYNMR_PYTHON")


@pytest.fixture
def lab_home(monkeypatch, tmp_path):
    """A made-up home folder; none of the PyNMR settings set."""
    home = tmp_path / "sliferlab"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)
    return home


def test_no_user_name_is_written_into_the_check():
    text = Path(ps.__file__).read_text()
    assert "/home/" not in text.replace("/home/utsav paths", "")
    assert not hasattr(ps, "EXPECTED_CWD") and not hasattr(ps, "EXPECTED_EXE")


def test_pynmr_folder_is_jlab_pynmr_in_the_home_folder(lab_home, monkeypatch):
    assert ps.expected_cwd() == lab_home / "jlab_pynmr"
    monkeypatch.setenv("PYNMR_DIR", str(lab_home / "elsewhere"))
    assert ps.expected_cwd() == lab_home / "elsewhere"


@pytest.mark.parametrize("conda", ["miniforge3", "miniconda3", "anaconda3"])
@pytest.mark.parametrize("env", ["pynmr312", "pynmr"])
def test_python_of_a_pynmr_conda_env_in_the_home_folder(lab_home, conda, env):
    home = lab_home.resolve()
    assert ps.exe_allowed(home / conda / "envs" / env / "bin" / "python3.12")
    assert ps.exe_allowed(home / conda / "envs" / env / "bin" / "python")


def test_other_pythons_are_refused(lab_home, tmp_path):
    home = lab_home.resolve()
    for exe in (home / "miniforge3/envs/genesis-p1/bin/python",     # another env
                home / "miniforge3/bin/python",                    # conda's base
                home / "miniforge3/envs/pynmr312/bin/bash",        # not python
                tmp_path.resolve() / "other/miniforge3/envs/pynmr312/bin/python",  # another home
                Path("/usr/bin/python3")):
        assert not ps.exe_allowed(exe), exe


def test_conda_env_and_python_settings(lab_home, monkeypatch, tmp_path):
    home = lab_home.resolve()
    monkeypatch.setenv("PYNMR_CONDA_ENV", "nmr2027")
    assert ps.exe_allowed(home / "miniforge3/envs/nmr2027/bin/python")
    assert not ps.exe_allowed(home / "miniforge3/envs/pynmr312/bin/python")
    monkeypatch.setenv("PYNMR_PYTHON", "/opt/pynmr/bin/python")
    assert ps.exe_allowed(Path("/opt/pynmr/bin/python").resolve())
    assert not ps.exe_allowed(home / "miniforge3/envs/nmr2027/bin/python")


@pytest.mark.skipif(not Path("/proc/self/stat").exists(), reason="needs Linux /proc")
def test_a_running_pynmr_in_the_home_folder_is_recognised(lab_home, monkeypatch):
    """A real process: pynmr_main.py -p Deuteron, run from ~/jlab_pynmr."""
    folder = lab_home / "jlab_pynmr"
    folder.mkdir()
    (folder / "pynmr_main.py").write_text("import time\ntime.sleep(30)\n")
    monkeypatch.setenv("PYNMR_PYTHON", str(Path(sys.executable).resolve()))
    for profile, expected in (("Deuteron", True), ("Proton", False)):
        proc = subprocess.Popen([sys.executable, "pynmr_main.py", "-p", profile], cwd=folder)
        try:
            time.sleep(0.3)
            pinned = PinnedPyNMRProducer(proc.pid, ps.process_start_ticks(proc.pid))
            assert pinned.matches_process() is expected
            if expected:      # the same process, run from another folder, is refused
                monkeypatch.setenv("PYNMR_DIR", str(lab_home / "elsewhere"))
                assert not pinned.matches_process()
                monkeypatch.delenv("PYNMR_DIR")
        finally:
            proc.kill()
            proc.wait()
