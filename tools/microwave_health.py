"""Is the microwave stack running and talking to its instruments?  Read-only.

Elena Long (2026-12-10).  After a network drop on the DAQ the UCA supply's
IOC stayed up but lost the supply ("*IDN?: [Errno 104] Connection reset by
peer"), and the Lab Brick, robot, supervisor and microwave archiver IOCs had
exited.  `microwave_physical.sh stop` then kept the two survivors (it could
not read the UCA back at 5 V), and start.sh skipped the microwaves because
their IOC manager was running.  This check says which part is down and what
to do; start.sh (step 9), stop.sh (step 1, --brief: it then stops the IOCs
itself, Ells 2026-12-14) and microwave_clear.sh call it.

    python tools/microwave_health.py            # the IOCs, through EPICS (caget only)
    python tools/microwave_health.py --uca      # ask the UCA supply itself for *IDN?
                                                # (only while its IOC is stopped)

Exit status 0: everything answers and is connected; 1: something is not.
Nothing here writes a PV or changes the supply.
"""
import argparse
import asyncio
import os
import socket
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPD_SETTINGS = ROOT / "configs/commissioning/microwave_physical/spd1305x/settings.yaml"
# the CA ports of scripts/microwave_physical.sh (ALL_CA)
CA_LIST = "127.0.0.1:5094 127.0.0.1:5066 127.0.0.1:5067 127.0.0.1:5069 127.0.0.1:5085 127.0.0.1:5087"

# (label, PV that answers when the IOC runs, whether its value says "connected")
PARTS = (
    ("UCA supply IOC (SPD1305X)", "UNH:GEN:MW:PS:COMM", True),
    ("Lab Brick IOC (Vaunix)", "UNH:GEN:MW:SRC:MW_Connected", True),
    ("Robot IOC (PCL602)", "UNH:GEN:MW:ROBOT:COMM_STATUS", True),
    ("Supervisor IOC", "UNH:GEN:MW:SUP:RFEnable", False),
    ("Microwave archiver", "UNH:GEN:Archive_Status", False),
)
UCA_EXTRA = ("UNH:GEN:MW:PS:ERROR", "UNH:GEN:MW:PS:VMEAS", "UNH:GEN:MW:PS:OUTPUT_RBV")
STUCK_WORDS = ("connection reset", "errno 104", "broken pipe", "errno 32")

PANEL = ("  1. Look at the UCA supply's front panel. Output ON at about 5.0 V is safe (full attenuation).\n"
         "     Output OFF or near 0 V means NO attenuation: if the RF could be on, switch the VDI-175T off.")
CLEAR = ("  2. Run  start_cooldown/microwave_clear.sh . It sends RF off and UCA 5 V where it can, stops the\n"
         "     microwave IOCs after you type CLEAR, checks the UCA supply, and offers to start them again.\n"
         "     It never touches the cryo, magnet, fitter or NMR.")
STUCK = ("  The UCA supply drops the connection as soon as it is asked who it is: its network port is stuck\n"
         "  (2026-10-23 and 2026-12-10). Power-cycling the supply fixed it on 2026-12-10. Switch the VDI-175T\n"
         "  off first: the supply comes back with its output off, which is NO attenuation.")


def is_stuck(error):
    text = str(error).lower()
    return any(word in text for word in STUCK_WORDS)


def diagnose(readings, advice=True):
    """readings: PV -> value, or an Exception when the PV did not answer.

    Returns (ok, lines): one line per part, then (``advice``) what to do when
    not ok.  stop.sh asks without advice: it stops the IOCs itself.
    """
    lines, ok, stuck = [], True, False
    for label, pv, says_connected in PARTS:
        value = readings.get(pv)
        if isinstance(value, Exception) or value is None:
            ok = False
            lines.append(f"[DOWN] {label}: not running (no answer)")
            continue
        if says_connected and int(float(value)) != 1:
            ok = False
            detail = ""
            if pv == "UNH:GEN:MW:PS:COMM":
                error = readings.get("UNH:GEN:MW:PS:ERROR")
                if error and not isinstance(error, Exception):
                    detail = f": {error}"
                    stuck = is_stuck(error)
            lines.append(f"[DOWN] {label}: running, but not connected to its instrument{detail}")
            continue
        extra = ""
        if pv == "UNH:GEN:MW:PS:COMM":
            v, out = (readings.get(p) for p in UCA_EXTRA[1:])
            if not isinstance(v, Exception) and not isinstance(out, Exception) and v is not None:
                extra = f" (UCA {float(v):.2f} V, output {'ON' if int(float(out)) else 'OFF'})"
        lines.append(f"[OK]   {label}{extra}")
    if not ok and not advice:
        if stuck:
            lines.append(STUCK)
    elif not ok:
        lines.append("")
        lines.append("The microwaves cannot be fully controlled. To get control back:")
        lines.append(PANEL)
        lines.append(CLEAR)
        if stuck:
            lines.append("")
            lines.append(STUCK)
    return ok, lines


async def read_all(caget, timeout=2.0):
    pvs = [pv for _, pv, _ in PARTS] + list(UCA_EXTRA)

    async def one(pv):
        try:
            return await caget(pv, timeout=timeout)
        except Exception as exc:          # a timeout: the IOC is not running
            return exc
    values = await asyncio.gather(*(one(pv) for pv in pvs))
    return dict(zip(pvs, values))


def uca_identity(host=None, port=None, timeout=3.0):
    """Ask the supply for *IDN? on its raw SCPI port.  Returns (ok, text).

    A query only; run it while the UCA IOC is stopped, so the two do not
    compete for the supply's socket.
    """
    if host is None or port is None:
        spd = yaml.safe_load(SPD_SETTINGS.read_text())["spd1305x"]
        host, port = host or spd["ip"], port or int(spd.get("port", 5025))
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            s.sendall(b"*IDN?\n")
            reply = b""
            while not reply.endswith(b"\n"):
                chunk = s.recv(4096)
                if not chunk:
                    break
                reply += chunk
    except OSError as exc:
        return False, f"{host}:{port}: {exc}"
    text = reply.decode("ascii", "replace").strip()
    return "SPD1305X" in text.upper(), text or f"{host}:{port}: no reply"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--uca", action="store_true",
                        help="ask the UCA supply itself (*IDN?), not the IOCs")
    parser.add_argument("--brief", action="store_true",
                        help="which part is down, without the what-to-do steps")
    args = parser.parse_args(argv)
    if args.uca:
        ok, text = uca_identity()
        if ok:
            print(f"[OK]   the UCA supply answers: {text}")
        else:
            print(f"[DOWN] the UCA supply does not answer *IDN?: {text}")
            print(STUCK if is_stuck(text) else
                  "  Check its network cable and power; power-cycle it with the VDI-175T off.")
        return 0 if ok else 1
    # the microwave ports only, whatever the shell has set (as microwave_physical.sh does)
    os.environ["EPICS_CA_ADDR_LIST"] = CA_LIST
    os.environ["EPICS_CA_AUTO_ADDR_LIST"] = "NO"
    from aioca import caget
    ok, lines = diagnose(asyncio.run(read_all(caget)), advice=not args.brief)
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
