"""The cryo stop never refuses because of the cold-board supply.

Ells, 2026-12-08: the cold-board supply is the NMR varactor bias (0-19 V,
normally ON while running), not a heater, and its IOC is read-only, so
stopping the IOC leaves the supply as it is.  The old check refused to stop
while Coldboard_Mode read ON or unreadable, which left every cryo IOC running
and blocked every Genesis restart.  The check is now report only.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CRYO = ROOT / "scripts" / "cryo_physical.sh"


def cryo_text():
    return CRYO.read_text().replace("\r\n", "\n")


def report_function():
    text = cryo_text()
    match = re.search(r"report_coldboard_state\(\)\n\{.*?\nPY_COLD\n\}\n", text, re.S)
    assert match, "report_coldboard_state() not found in cryo_physical.sh"
    return match.group(0)


def stop_stack_body():
    text = cryo_text()
    match = re.search(r"stop_stack\(\)\n\{(.*?)\n\}\n", text, re.S)
    assert match, "stop_stack() not found"
    return match.group(1)


def test_stop_reports_the_cold_board_instead_of_refusing():
    body = stop_stack_body()
    assert "report_coldboard_state" in body
    assert "coldboard_safe_to_release" not in cryo_text()
    assert "Refusing to abandon" not in cryo_text()
    # report first, then everything else is still stopped after it
    assert body.index("report_coldboard_state") < body.index("STOP CRYO IOC OWNERS")


def test_the_report_never_raises_or_exits_with_failure():
    func = report_function()
    python = func.split("<<'PY_COLD'", 1)[1]
    assert "SystemExit" not in python
    assert "sys.exit" not in python
    assert "<<'PY_COLD' || true" in func


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
@pytest.mark.parametrize("python_says, python_exit", [
    ("[INFO] UNH:GEN:CRYO:COLDBOARD:Coldboard_Mode = 1", 0),   # output ON
    ("Traceback: no aioca / CA timeout", 1),                      # unreadable, crashed
])
def test_stop_carries_on_whatever_the_cold_board_reads(tmp_path, python_says, python_exit):
    fake_python = tmp_path / "python"
    fake_python.write_text(f"#!/bin/sh\ncat >/dev/null\necho '{python_says}'\nexit {python_exit}\n")
    fake_python.chmod(0o755)
    script = tmp_path / "run.sh"
    script.write_text(
        "set -euo pipefail\n"
        f"PYTHON_BIN='{fake_python.as_posix()}'\n"
        "session_name() { echo genesis-cryo-siglent-coldboard; }\n"
        "session_exists() { return 0; }\n"          # the cold-board IOC is running
        "ca_list() { echo 127.0.0.1:5064; }\n"
        + report_function()
        + "report_coldboard_state\n"
        "echo CARRIED-ON\n"
    )
    result = subprocess.run(["bash", script.as_posix()], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "CARRIED-ON" in result.stdout
