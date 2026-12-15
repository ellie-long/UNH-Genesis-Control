"""The microwave health check and the stuck-stack clear (2026-12-10).

Offline: no EPICS, no screen sessions, no instrument.  The UCA *IDN? check
talks to a socket server on 127.0.0.1 only.
"""
import asyncio
import socket
import struct
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import microwave_clear as MC  # noqa: E402
import microwave_health as MH  # noqa: E402


def healthy():
    return {
        "UNH:GEN:MW:PS:COMM": 1, "UNH:GEN:MW:SRC:MW_Connected": 1,
        "UNH:GEN:MW:ROBOT:COMM_STATUS": 1, "UNH:GEN:MW:SUP:RFEnable": 0,
        "UNH:GEN:Archive_Status": 1, "UNH:GEN:MW:PS:ERROR": "",
        "UNH:GEN:MW:PS:VMEAS": 5.001, "UNH:GEN:MW:PS:OUTPUT_RBV": 1,
    }


def test_all_connected_is_ok_and_shows_the_uca_voltage():
    ok, lines = MH.diagnose(healthy())
    assert ok
    assert all(line.startswith("[OK]") for line in lines)
    assert "UCA 5.00 V, output ON" in lines[0]


def test_the_2026_12_10_failure_says_what_is_down_and_what_to_do():
    readings = healthy()
    readings["UNH:GEN:MW:PS:COMM"] = 0
    readings["UNH:GEN:MW:PS:ERROR"] = "*IDN?: [Errno 104] Connection reset by peer"
    for pv in ("UNH:GEN:MW:SRC:MW_Connected", "UNH:GEN:MW:ROBOT:COMM_STATUS",
               "UNH:GEN:MW:SUP:RFEnable", "UNH:GEN:Archive_Status"):
        readings[pv] = TimeoutError("User specified timeout on IO operation expired")
    ok, lines = MH.diagnose(readings)
    text = "\n".join(lines)
    assert not ok
    assert "[DOWN] UCA supply IOC (SPD1305X): running, but not connected" in text
    assert "Connection reset by peer" in text
    for label in ("Lab Brick", "Robot", "Supervisor", "archiver"):
        assert any(label in line and "not running" in line for line in lines)
    assert "front panel" in text and "VDI-175T" in text
    assert "microwave_clear.sh" in text
    assert "Power-cycling the supply" in text      # the stuck-port advice


def test_a_plain_disconnect_does_not_claim_a_stuck_port():
    readings = healthy()
    readings["UNH:GEN:MW:PS:COMM"] = 0
    readings["UNH:GEN:MW:PS:ERROR"] = "timed out"
    ok, lines = MH.diagnose(readings)
    assert not ok
    assert "Power-cycling" not in "\n".join(lines)


def test_read_all_turns_timeouts_into_errors():
    async def caget(pv, timeout):
        if pv.startswith("UNH:GEN:MW:ROBOT"):
            raise TimeoutError("no answer")
        return 1
    readings = asyncio.run(MH.read_all(caget))
    assert isinstance(readings["UNH:GEN:MW:ROBOT:COMM_STATUS"], Exception)
    assert readings["UNH:GEN:MW:PS:COMM"] == 1


def serve_once(reply=None, reset=False):
    """A one-connection SCPI stand-in on 127.0.0.1; returns its port."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def run():
        conn, _ = server.accept()
        conn.recv(64)
        if reset:      # RST, as the stuck supply did
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        else:
            conn.sendall(reply)
        conn.close()
        server.close()
    threading.Thread(target=run, daemon=True).start()
    return server.getsockname()[1]


def test_uca_identity_reads_the_supply():
    port = serve_once(b"Siglent Technologies,SPD1305X,SPD13ABC,1.01\n")
    ok, text = MH.uca_identity("127.0.0.1", port)
    assert ok and "SPD1305X" in text


def test_uca_identity_reports_a_reset_as_stuck():
    port = serve_once(reset=True)
    ok, text = MH.uca_identity("127.0.0.1", port)
    assert not ok
    if sys.platform != "win32":      # Windows words the reset differently
        assert MH.is_stuck(text)


def test_uca_identity_refuses_another_instrument():
    port = serve_once(b"Siglent Technologies,SPD3303X-E,X,1\n")
    assert MH.uca_identity("127.0.0.1", port)[0] is False


# ---- the clear -------------------------------------------------------------

class Runtime:
    """Screen sessions and owned processes, as microwave_shutdown sees them."""

    def __init__(self, names):
        self.sessions, self.parents, self.owned = {}, {}, {}
        for i, name in enumerate(names):
            screen_pid, pid = 100 * (i + 1), 100 * (i + 1) + 1
            self.sessions[name] = [f"{screen_pid}.{name}"]
            self.parents[pid] = screen_pid
            self.parents[screen_pid] = 1
            self.owned[pid] = name
        self.quits = []

    async def close_gui(self):
        raise RuntimeError("no Phoebus")       # must not stop the clear

    def snapshot(self):
        return ({k: list(v) for k, v in self.sessions.items()}, dict(self.parents),
                dict(self.owned), {})

    def quit(self, sid):
        name = sid.split(".", 1)[1]
        self.quits.append(name)
        self.sessions.pop(name)
        self.owned = {p: n for p, n in self.owned.items() if n != name}


class IO:
    def __init__(self, dead=(), archive_closes=True):
        self.dead, self.archive_closes, self.puts = dead, archive_closes, []

    async def caput(self, pv, value, wait=True, timeout=3):
        if any(pv.startswith(d) for d in self.dead):
            raise TimeoutError("no answer")
        self.puts.append((pv, value))

    async def caget(self, pv, timeout=2):
        if not self.archive_closes:
            raise TimeoutError("no answer")
        return 0


def test_clear_stops_what_tonight_left_running_and_sends_uca_5v():
    runtime = Runtime(["mw_spd1305x", "ioc-manager"])
    io = IO()
    kept = asyncio.run(MC.clear(runtime, io, sleep=lambda s: asyncio.sleep(0)))
    assert kept == []
    assert runtime.quits == ["mw_spd1305x", "ioc-manager"]
    assert io.puts == [("UNH:GEN:MW:PS:VSET_CMD", 5.0)]


def test_clear_goes_on_when_an_ioc_does_not_answer_and_never_switches_the_uca_off():
    runtime = Runtime(["mw_supervisor", "mw_spd1305x", "ioc-manager"])
    io = IO(dead=("UNH:GEN:MW:PS",))
    asyncio.run(MC.clear(runtime, io, sleep=lambda s: asyncio.sleep(0)))
    assert runtime.quits == ["mw_supervisor", "mw_spd1305x", "ioc-manager"]
    assert ("UNH:GEN:MW:SUP:RFEnable", 0) in io.puts
    assert not any("OUTPUT" in pv for pv, _ in io.puts)
    assert not any("OUTPUT" in pv for _, pv, _ in MC.SAFE_COMMANDS)


def test_an_archiver_that_will_not_close_is_kept_not_killed():
    runtime = Runtime(["archiver", "ioc-manager"])
    io = IO(archive_closes=False)
    kept = asyncio.run(MC.clear(runtime, io, sleep=lambda s: asyncio.sleep(0)))
    assert kept == ["archiver"]
    assert runtime.quits == ["ioc-manager"]


def test_nothing_to_clear():
    assert asyncio.run(MC.clear(Runtime([]), IO())) == []


def test_safe_commands_match_the_stop():
    text = (ROOT / "tools" / "microwave_shutdown.py").read_text()
    for _, pv, value in MC.SAFE_COMMANDS:
        assert f"('{pv}', {value})" in text


@pytest.mark.parametrize("script", ["start.sh", "stop.sh", "microwave_clear.sh"])
def test_scripts_point_to_the_clear(script):
    text = (ROOT / "start_cooldown" / script).read_text()
    assert "microwave_health" in text or "microwave_clear" in text


def test_the_clear_waits_for_a_person():
    text = (ROOT / "start_cooldown" / "microwave_clear.sh").read_text()
    assert '"$ans" != "CLEAR"' in text


def test_brief_has_no_steps_but_keeps_the_stuck_note():
    readings = healthy()
    readings["UNH:GEN:MW:PS:COMM"] = 0
    readings["UNH:GEN:MW:PS:ERROR"] = "*IDN?: [Errno 104] Connection reset by peer"
    ok, lines = MH.diagnose(readings, advice=False)
    text = "\n".join(lines)
    assert not ok and "microwave_clear.sh" not in text and "Power-cycling" in text


def test_stop_stops_the_microwave_iocs_even_when_utsavs_stop_keeps_them(tmp_path):
    # Ells (2026-12-14): stop.sh must not leave them running (that ended in a
    # reboot).  Run its step 1 with stand-ins: Utsav's stop keeps everything,
    # the clear tool fails (ownership not provable); the by-name stop must get
    # the IOCs and then their manager, and nothing else.
    import re
    import subprocess
    text = (ROOT / "start_cooldown" / "stop.sh").read_text(encoding="utf-8")
    step = text[text.index('step "1. Microwaves'):text.index('step "2. Phoebus')]
    sessions = ["111.ioc-manager", "222.mw_spd1305x", "333.mw_pcl602", "444.genesis-cryo-ls224-fridge",
                "555.pynmr"]
    state = tmp_path / "sessions"
    state.write_text("\n".join(sessions))
    quits = tmp_path / "quits"
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "screen").write_text(f"""#!/bin/bash
if [[ "$1" == "-ls" ]]; then
  echo "There are screens on:"; while read -r s; do printf '\\t%s\\t(Detached)\\n' "$s"; done < {state}
elif [[ "$1" == "-S" && "$3" == "-X" && "$4" == "quit" ]]; then
  echo "$2" >> {quits}; grep -vx "$2" {state} > {state}.new; mv {state}.new {state}
fi
""")
    (bin_ / "screen").chmod(0o755)
    (bin_ / "timeout").write_text("#!/bin/bash\necho '[FAIL] Safety verification failed'\n")
    (bin_ / "timeout").chmod(0o755)
    script = f"""
step() {{ echo "== $*"; }}
microwave_health() {{ echo "[DOWN] UCA supply IOC"; }}
PY=false
{step}
"""
    out = subprocess.run(["bash", "-c", script], env={"PATH": f"{bin_}:/usr/bin:/bin"},
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    stopped = quits.read_text().split()
    assert stopped == ["222.mw_spd1305x", "333.mw_pcl602", "111.ioc-manager"], stopped
    assert "444.genesis-cryo-ls224-fridge" in state.read_text() and "555.pynmr" in state.read_text()
    assert "[CHECK]" in out.stdout and "front panel" in out.stdout
    assert not re.search(r"pynmr", step, re.I)
