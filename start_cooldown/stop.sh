#!/usr/bin/env bash
# Stop the Genesis live system and copy the data to Windows (a copy: WSL
# keeps the originals; nothing is ever deleted).
#
#   stop.sh                      # microwaves, Phoebus, fitter, magnet, trend history, archivers, cryo
#   stop.sh --cryo-readonly-kill # if the cryo stop leaves cryo IOCs running (for example an old
#                                # cryo archiver it could not disable): stop them directly.  Genesis never
#                                # writes the cold board, so its output is unchanged.  The cold-board
#                                # output no longer blocks the cryo stop (Ells, 2026-12-08).
#
# PyNMR is NEVER stopped here (Ells, 2026-11-18): close its window yourself
# when you want it stopped (it may ask "Exit While Running?", which only a
# person should answer).  So Genesis can be stopped and restarted under a
# running PyNMR: start.sh finds it running and leaves it alone.  Every
# pattern below names a Genesis process only; tests/test_start_cooldown_scripts.py
# checks that none of them reaches a running pynmr_main.py.
set -uo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
genesis_env
force_cryo=0
[[ "${1:-}" == "--cryo-readonly-kill" ]] && force_cryo=1
cd "$ROOT" || exit 1
step() { printf '\n===== %s =====\n' "$*"; }

quit_session() {   # screen session name, process pattern
    local s
    for s in $(screen -ls 2>/dev/null | grep -oE "[0-9]+\.$1\b"); do screen -S "$s" -X quit; done
    sleep 1
    local pid
    for pid in $(pgrep -f "$2"); do [[ "$pid" != "$$" ]] && kill "$pid" 2>/dev/null; done
    echo "[STOPPED] $1"
}

step "1. Microwaves (Utsav's stop: RF off, safe UCA baseline)"
mw_up() { screen -ls 2>/dev/null | grep -qE "[0-9]+\.(ioc-manager|mw_[a-z0-9_-]+)[[:space:]]"; }
if mw_up; then
    timeout 180 ./scripts/microwave_physical.sh stop 2>&1 | tail -6
    if mw_up; then
        # Ells (2026-12-14): a stop that leaves the microwave IOCs running ends in a
        # reboot, which kills them without sending anything.  So: say what is
        # down, send RF off and UCA 5.0 V where an IOC still answers, and stop
        # them (tools/microwave_clear.py; it never switches the UCA output off).
        echo
        echo "[WARN] Utsav's microwave stop kept its IOCs: it could not read back RF off and the UCA at 5 V."
        microwave_health --brief | sed 's/^/       /'
        echo "       Stopping them anyway: RF off and UCA 5.0 V are sent first where an IOC answers."
        "$PY" tools/microwave_clear.py 2>&1 | sed 's/^/       /'
        # anything still there (ownership not provable): stop the sessions by name,
        # the IOCs first, their manager last
        for s in $(screen -ls 2>/dev/null | grep -oE "[0-9]+\.mw_[a-z0-9_-]+") \
                 $(screen -ls 2>/dev/null | grep -oE "[0-9]+\.ioc-manager"); do
            screen -S "$s" -X quit && echo "       [STOPPED] $s (by name)"
        done
        echo "[CHECK] Genesis could not confirm the microwave hardware state: look at the UCA supply's"
        echo "        front panel (output ON at about 5.0 V) and the Lab Brick (RF off)."
    fi
else
    echo "[--] not running"
fi

step "2. Phoebus, fitter, magnet IOC, trend history"
quit_session genesis-phoebus "product-5.0.5.jar"
quit_session genesis-fitter "online_fitter.epics_run"
quit_session genesis-magnet "master_ioc.py -s configs/magnet_physical/ips120"
quit_session genesis-hist "trend_history -i trend_history"

step "3. Archiver (stopped properly, so it flushes)"
# Elena Long (2026-12-14): Ben's archive_2 (it supersedes the master archiver);
# each recorder closes its files on SIGTERM
# A recorder that will not stop is reported, and the shutdown goes on (Ben, PR #6)
archive_failed=0
if ! "$PY" "$ROOT/archive_2/run.py" all stop 2>&1 | sed 's/^/[archive_2] /'; then
    archive_failed=1
    echo "[FAIL] archive_2 did not stop every recorder; see its recorder logs in the Genesis data folder."
fi
# the master archiver is no longer started; stop one left from before the change
if pgrep -f "archive[.]master_service" >/dev/null; then
    "$PY" -m archive.master_service stop 2>&1 | tail -2
fi

step "4. Cryo stack"
timeout 300 ./scripts/cryo_physical.sh stop 2>&1 | tail -4
if screen -ls | grep -q "genesis-cryo-"; then
    if ((force_cryo)); then
        quit_session genesis-cryo-siglent-coldboard "configs/target_physical/siglent_coldboard"
        for s in $(screen -ls | grep -oE "genesis-cryo-[a-z0-9-]+" | sort -u); do screen -S "$s" -X quit; done
        sleep 2
        for pid in $(pgrep -f "master_ioc.py -s configs/target_physical/|ioc_manager.py -s configs/target_physical/"); do
            [[ "$pid" != "$$" ]] && kill "$pid" 2>/dev/null
        done
        echo "[STOPPED] read-only cryo IOCs (cold-board output unchanged)"
    else
        echo "[WARN] the cryo stop left cryo IOCs running (see its messages above)."
        echo "       To stop them anyway, run: $0 --cryo-readonly-kill"
    fi
fi

step "5. Copy the data (copy, never move)"
# DATA_COPY_DIR, else the Windows home folder (WSL); on plain Linux, set DATA_COPY_DIR
copy_dir="${DATA_COPY_DIR:-}"
if [[ -z "$copy_dir" ]] && command -v cmd.exe >/dev/null; then
    win_home="$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')"
    [[ -n "$win_home" ]] && copy_dir="$(wslpath -u "$win_home" 2>/dev/null)"
fi
data_root="$(genesis_data_root)"
if [[ -z "$copy_dir" ]]; then
    echo "[SKIP] set DATA_COPY_DIR in $ENV_FILE to copy the data ($data_root) somewhere else"
else
    dest="$copy_dir/Genesis_live_$(date +%F)"
    mkdir -p "$dest"
    [[ -n "$data_root" && -d "$data_root" ]] && cp -a "$data_root" "$dest/"
    cp -a "$ROOT/logs" "$dest/genesis-logs" 2>/dev/null
    cp -a "$ROOT/online_fitter/logs" "$dest/online_fitter-logs" 2>/dev/null
    echo "[COPIED] $(du -sh "$dest" | cut -f1) to $dest (data: $data_root)"
fi

step "Left running"
genesis_sessions | sed 's/^/  /'
genesis_sessions | grep -q . || echo "  no Genesis sessions"
if pynmr_running; then
    echo "PyNMR is still running, on purpose: close its window yourself when you want it stopped."
    echo "To restart only Genesis, run start.sh now: it finds PyNMR running and leaves it alone."
fi
if ((archive_failed)); then
    echo
    echo "[FAIL] archive_2 did not stop every recorder (step 3): check it before switching off."
    exit 1
fi
