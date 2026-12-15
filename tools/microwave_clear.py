"""Stop a stuck microwave stack by hand (start_cooldown/microwave_clear.sh runs this).

Elena Long (2026-12-10).  `microwave_physical.sh stop` (tools/microwave_shutdown.py)
stops the microwave IOCs only after it reads back RF off and the UCA at 5 V.
When an IOC has lost its instrument, as the UCA supply's did after a network
drop on 2026-12-10, that read-back never comes, the IOCs are kept, and start.sh
then skips the microwaves because their manager is still running.  This is the
way out, run by a person who has looked at the UCA supply's front panel:

  1. the same safe commands as the stop (supervisor RF off, Lab Brick RF off,
     UCA 5.0 V, robot to manual), sent where an IOC still answers; a command
     that cannot be sent is reported and the clear goes on;
  2. the microwave archiver is closed properly first (its files flushed); if
     it does not close, it is left running and reported, never killed;
  3. the microwave sessions are stopped, chosen by microwave_shutdown's
     ownership rules (this repository's microwave_physical profile only).

It never switches the UCA output off: that is no attenuation (full power).
"""
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import microwave_shutdown as MS  # noqa: E402

# the same commands as microwave_shutdown.establish_safe, in its order
SAFE_COMMANDS = (
    ("mw_supervisor", "UNH:GEN:MW:SUP:RFEnable", 0),
    ("mw_vaunix_lms", "UNH:GEN:MW:SRC:MW_RF_CMD", 0),
    ("mw_spd1305x", "UNH:GEN:MW:PS:VSET_CMD", 5.0),
    ("mw_pcl602", "UNH:GEN:MW:ROBOT:CONTROL_MODE", 0),
)


async def send_safe(names, io):
    for name, pv, value in SAFE_COMMANDS:
        if name not in names:
            continue
        try:
            await io.caput(pv, value, wait=True, timeout=3)
            print(f"[COMMAND] {pv} <- {value}")
        except Exception as exc:
            print(f"[WARN] {pv} <- {value} not sent ({exc or type(exc).__name__})")


async def clear(runtime, io, sleep=asyncio.sleep, timeout=5, now=time.monotonic):
    """Returns the names left running (an archiver that would not close)."""
    try:
        await runtime.close_gui()
    except Exception as exc:
        print(f"[WARN] the microwave Phoebus window was not closed ({exc}); going on")
    selected = MS.ownership(runtime.snapshot())
    if not selected:
        print("[--] no microwave IOC sessions to clear")
        return []
    print("Clearing: " + ", ".join(n for n in MS.ORDER if n in selected))
    await send_safe(selected, io)
    kept = []
    for name in MS.ORDER:
        if name not in selected:
            continue
        if name == "archiver":
            try:
                await MS.close_archive(io)
            except Exception as exc:
                print(f"[WARN] the microwave archiver did not close its files ({exc}); "
                      f"left running so nothing it holds is lost")
                kept.append(name)
                continue
        # identity again right before each stop; never a name-only quit
        current = MS.ownership(runtime.snapshot())
        if current.get(name) != selected[name]:
            raise RuntimeError(f"{name} changed while clearing; stopped here")
        runtime.quit(selected[name])
        deadline = now() + timeout
        while True:
            sessions, _, owned, _ = runtime.snapshot()
            if selected[name] not in sessions.get(name, []) and name not in owned.values():
                break
            if now() >= deadline:
                raise RuntimeError(f"{name} (session {selected[name]}) did not stop")
            await sleep(0.2)
        print(f"[STOPPED] {name}")
    return kept


def main():
    import os
    from microwave_health import CA_LIST
    os.environ["EPICS_CA_ADDR_LIST"] = CA_LIST     # as microwave_physical.sh stop
    os.environ["EPICS_CA_AUTO_ADDR_LIST"] = "NO"
    import aioca
    try:
        kept = asyncio.run(clear(MS.LocalRuntime(ROOT), aioca))
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        print("       See which sessions are left with: screen -ls", file=sys.stderr)
        return 1
    return 2 if kept else 0


if __name__ == "__main__":
    sys.exit(main())
