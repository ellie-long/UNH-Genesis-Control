#!/usr/bin/env bash
# Get control of the microwaves back when their stack is stuck.  Elena Long (2026-12-10).
#
# Use it when stop.sh says "the microwave stop kept its IOCs", or start.sh says
# the microwave stack is running but not connected.  (On 2026-12-10 a network
# drop left the UCA supply's IOC unable to reach the supply, and the other
# microwave IOCs had exited; power-cycling the UCA supply fixed the supply.)
#
#   1. shows which microwave IOC is down or disconnected (read-only)
#   2. after you type CLEAR: sends RF off and UCA 5 V where it can, then stops
#      the microwave IOCs (tools/microwave_clear.py).  Never the UCA output
#      off, and nothing else: cryo, magnet, fitter, Phoebus and PyNMR stay up.
#   3. asks the UCA supply itself who it is, and says to power-cycle it if not
#   4. offers to start the microwave stack again (you type READY there)
#
# Only a person answers its prompts.
set -uo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
genesis_env
cd "$ROOT" || exit 1
step() { printf '\n===== %s =====\n' "$*"; }

step "1. The microwave stack now"
microwave_health
mw_sessions() { screen -ls 2>/dev/null | grep -oE "[0-9]+\.(ioc-manager|mw_[a-z0-9_-]+|archiver)[[:space:]]" | sed 's/^[0-9]*\.//'; }
if mw_sessions | grep -q .; then
    echo
    echo "Before clearing, look at the UCA supply's front panel. Output ON at about 5.0 V is safe"
    echo "(full attenuation). Output OFF or near 0 V is NO attenuation: if the RF could be on,"
    echo "switch the VDI-175T off first."
    read -r -p "Type CLEAR to stop the microwave IOCs (RF off and UCA 5 V are sent first), or Enter to leave them: " ans
    if [[ "$ans" != "CLEAR" ]]; then
        echo "[--] left as they are"
        exit 0
    fi
    step "2. Clearing the microwave IOCs"
    "$PY" tools/microwave_clear.py
    rc=$?
    ((rc == 1)) && exit 1
else
    echo "[--] no microwave IOC sessions running"
fi

step "3. The UCA supply itself"
if ! "$PY" tools/microwave_health.py --uca; then
    echo
    echo "When the supply answers again, start the microwaves with: $ROOT/start_cooldown/start.sh"
    echo "(it fills in what is missing), or run this script again."
    exit 1
fi

step "4. Start the microwaves again"
if screen -ls 2>/dev/null | grep -qE "[0-9]+\.ioc-manager[[:space:]]"; then
    echo "[--] an IOC manager is still running (see above); not starting"
    exit 1
fi
echo "This sets the UCA to 5.0 V with its output on, then asks you to type READY. RF stays off."
read -r -p "Press Enter to start the microwave stack now, or type skip: " ans
if [[ "$ans" == "skip" ]]; then
    echo "[SKIP] start later with: $ROOT/start_cooldown/start.sh (it fills in what is missing)"
else
    ./scripts/microwave_physical.sh start
fi
