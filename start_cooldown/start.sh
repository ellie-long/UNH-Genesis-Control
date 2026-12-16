#!/usr/bin/env bash
# Start the whole Genesis live system (in WSL or Linux) for a cool-down:
# cryo stack (+ Pi bridges), trend history, magnet IOC, online fitter, Ben's
# archive_2 archiver, PyNMR, Phoebus with the Panopticon,
# then the microwave stack (you type READY at its physical-sequence prompt),
# then the optional SIG scope IOC (a failure there never stops anything).
# See Cooldown-Quick-Start-Guide.md at the top of the repository, and
# common.sh for the folder layout and the settings you can change.
#
#   start.sh                 # everything
#   start.sh --no-pynmr      # skip PyNMR          --no-microwaves   skip the microwave stack
#   start.sh --no-phoebus    # skip Phoebus
#   start.sh --magnet-read-only   # leave magnet control off (it is on by default)
#
# Each part is skipped if it is already running, so a second run only fills in
# what is missing.  Nothing here answers a safety prompt for you.
set -uo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
PHOEBUS_JAR="${PHOEBUS_JAR:-$HOME/phoebus/product-5.0.5/product-5.0.5.jar}"
genesis_env

want_pynmr=1 want_microwaves=1 want_phoebus=1 magnet_read_only=0
for arg in "$@"; do
    case "$arg" in
        --magnet-read-only) magnet_read_only=1 ;;
        --no-pynmr) want_pynmr=0 ;;
        --no-microwaves) want_microwaves=0 ;;
        --no-phoebus) want_phoebus=0 ;;
        *) echo "unknown option $arg"; exit 2 ;;
    esac
done

cd "$ROOT" || { echo "no Genesis repository at $ROOT (run setup.sh)"; exit 1; }
[[ -x "$PY" ]] || { echo "[FAIL] no Genesis Python environment ($VENV): run $ROOT/start_cooldown/setup.sh"; exit 1; }
mkdir -p logs
step() { printf '\n===== %s =====\n' "$*"; }
running() { screen -ls 2>/dev/null | grep -qE "[0-9]+\.$1[[:space:]]"; }

# Elena Long (2026-11-18): the simulation (start_cooldown_sim) uses the same PV names
if running cooldown-sim; then
    echo "[FAIL] a simulated cool-down is running on this computer; end it first:"
    echo "       $ROOT/start_cooldown_sim/stop.sh"
    exit 2
fi

step "0. Network and code"
reach() {   # host label
    if ping -c1 -W2 "$1" >/dev/null 2>&1; then echo "[OK]   $2 ($1)"; else echo "[WARN] $2 ($1) not answering"; fi
}
reach 192.168.1.12 "fridge LS224"
reach 192.168.1.250 "magnet serial server (TXI017)"
reach 192.168.1.19 "UCA supply"
reach 192.168.1.23 "microwave Pi"
reach 192.168.1.24 "cryo Pi"
reach 192.168.0.72 "JLab NMR FPGA (needs a 192.168.0.x/24 address)"

# Elena Long (2026-11-18): say so when this copy is behind its origin, so an
# old copy is not run by mistake
if timeout 15 git fetch -q origin 2>/dev/null; then
    branch="$(git branch --show-current)"
    behind="$(git rev-list --count "HEAD..origin/$branch" 2>/dev/null || echo 0)"
    if [[ "$branch" != "${GENESIS_BRANCH:-elong}" ]]; then
        echo "[NOTE] this copy is on ${branch:-a detached commit}, not ${GENESIS_BRANCH:-elong}: stop, then run"
        echo "       $ROOT/start_cooldown/update.sh"
    elif ((behind > 0)); then
        echo "[NOTE] this copy is $behind commit(s) behind origin/$branch: stop, then run"
        echo "       $ROOT/start_cooldown/update.sh"
    else
        echo "[OK]   code up to date ($(git log --oneline -1))"
    fi
fi
echo "[OK]   Genesis Python: $VENV"

step "1. This lab's settings in this copy (not committed)"
# The LS455 reports in tesla (UNIT? = T): its tesla_scale must be 1.0 until the
# driver takes the scale from UNIT? (2026-10-23 finding).
sed -i 's/^  tesla_scale: 0.0001$/  tesla_scale: 1.0     # LIVE: the LS455 reports tesla (UNIT? = T); not committed/' \
    configs/target_physical/ls455/settings.yaml
grep -q "tesla_scale: 1.0" configs/target_physical/ls455/settings.yaml && echo "[OK]   LS455 tesla_scale 1.0"
# Ells (2026-12-14): magnet control from Phoebus is on without asking;
# --magnet-read-only leaves it off for this start
if grep -q "^  write_enabled: false" configs/magnet_physical/ips120/settings.yaml; then
    if ((magnet_read_only)); then
        echo "[OK]   magnet read-only (--magnet-read-only)"
    else
        sed -i 's/^  write_enabled: false$/  write_enabled: true               # LIVE: control from Phoebus; not committed/' \
            configs/magnet_physical/ips120/settings.yaml
        echo "[OK]   magnet control from Phoebus enabled"
    fi
elif ((magnet_read_only)); then
    sed -i 's/^  write_enabled: true .*# LIVE: control from Phoebus; not committed$/  write_enabled: false/' \
        configs/magnet_physical/ips120/settings.yaml
    echo "[OK]   magnet read-only (--magnet-read-only)"
else
    echo "[OK]   magnet control from Phoebus enabled"
fi

step "2. Cryo stack (18 IOCs, Pi bridges)"
timeout 400 ./scripts/cryo_physical.sh start 2>&1 | grep -E "PASS|FAIL|WARN|READY|UP\]" | tail -8

step "3. Trend history (CA 5130)"
if running genesis-hist; then echo "[UP] already running"; else
    screen -dmS genesis-hist env EPICS_CAS_SERVER_PORT=5130 EPICS_PVAS_SERVER_PORT=5230 \
        bash -c "$PY -u master_ioc.py -s configs/target_physical/trend_history -i trend_history >> logs/trend_history_live.log 2>&1"
    echo "[STARTED]"
fi

step "4. Magnet IOC (CA 5131)"
if running genesis-magnet; then echo "[UP] already running"; else
    screen -dmS genesis-magnet env EPICS_CAS_SERVER_PORT=5131 EPICS_PVAS_SERVER_PORT=5231 \
        bash -c "$PY -u master_ioc.py -s configs/magnet_physical/ips120 -i ips120 >> logs/magnet_ips120_live.log 2>&1"
    echo "[STARTED] (if it stays disconnected, something else holds the supply's serial port 5001)"
fi

step "5. Online NMR fitter (CA 5100, sweeps on 8777)"
if running genesis-fitter; then echo "[UP] already running"; else
    # every Update Constants is saved under the data root and the newest reloaded at start
    # (Elena Long, 2026-12-09); without a data root the fitter starts on the material preset
    fit_constants=""
    if data_dir="$(genesis_data_root)" && [[ -n "$data_dir" ]]; then
        fit_constants="--constants-dir '$data_dir/archive/events/ssrf/fitter_constants'"
    fi
    screen -dmS genesis-fitter env EPICS_CAS_SERVER_PORT=5100 EPICS_PVA_SERVER_PORT=5101 EPICS_CA_MAX_ARRAY_BYTES=262144 \
        EPICS_CA_AUTO_ADDR_LIST=NO EPICS_CA_ADDR_LIST=127.0.0.1:5071 PYTHONPATH="$ROOT" \
        bash -c "$PY -u -m online_fitter.epics_run --material '${FITTER_MATERIAL:-d-butanol}' --mode equilibrium $fit_constants >> logs/genesis-fitter-live.log 2>&1"
    echo "[STARTED] material ${FITTER_MATERIAL:-d-butanol} (FITTER_MATERIAL in $ENV_FILE; also settable on the fitter screen)"
    if [[ -n "$fit_constants" ]]; then
        echo "          reloads the last Update Constants saved in $data_dir/archive/events/ssrf/fitter_constants"
    fi
fi

step "6. Archiver (read-only): Ben's archive_2"
# Elena Long (2026-12-14): Ben's archive_2 supersedes Utsav's master archiver
# (archive.master_service), which is no longer started (Ells).  Cryo,
# microwave, magnet and ssRF CSVs every 60 s, and the ssRF burn waveforms, in
# the Genesis data folder; headless here, its viewer opens on demand.  Since
# Ben's PR #6 the cryo and microwave stacks' own archivers do not run either;
# the Panopticon's trends refill from archive_2.  A recorder that fails is
# reported loudly, here and at the end, but the rest still starts (Elena Long,
# 2026-12-15): the cryo, magnet and microwave controls matter more than the record.
archive_failed=0
if "$PY" "$ROOT/archive_2/run.py" all start --no-gui 2>&1 | sed 's/^/[archive_2] /'; then
    echo "          its viewer opens as a tab beside the Panopticon (step 8; Archive button there),"
    echo "          or on its own: $ROOT/archive_2/gui/open_archive.sh"
else
    archive_failed=1
    echo "[FAIL] archive_2 did not start every recorder: that data is NOT being recorded."
    echo "       Check: $PY $ROOT/archive_2/run.py all status   (logs in the Genesis data folder)"
fi

if ((want_pynmr)); then
    step "7. PyNMR (conda env $PYNMR_CONDA_ENV)"
    if pynmr_running; then
        echo "[UP] already running: left as it is (restarting Genesis doesn't need a PyNMR restart;"
        echo "     its streamer reconnects to the fitter by itself)"
    elif ! pynmr_dir="$(find_pynmr)"; then
        echo "[SKIP] no jlab_pynmr next to $ROOT (or set PYNMR_DIR in $ENV_FILE)"
    elif [[ -z "$CONDA_BASE" || ! -d "$CONDA_BASE/envs/$PYNMR_CONDA_ENV" ]]; then
        echo "[SKIP] no conda env $PYNMR_CONDA_ENV${CONDA_BASE:+ in $CONDA_BASE} (set PYNMR_CONDA_ENV in $ENV_FILE)"
    else
        profile_args=""
        [[ -n "${PYNMR_PROFILE:-}" ]] && profile_args="-p '$PYNMR_PROFILE'"
        # Elena Long (2026-11-18): what the operators type by hand,
        #     cd ~/jlab_pynmr; conda activate pynmr312; python pynmr_main.py
        # from a shell with no other environment active (stacked conda envs bite:
        # see jlab_pynmr's unh/README.md).  `screen -r pynmr` shows its
        # console while it runs; logs/pynmr_live.log keeps it after.
        screen -L -Logfile "$ROOT/logs/pynmr_live.log" -dmS pynmr \
            env -u CONDA_DEFAULT_ENV -u CONDA_PREFIX -u CONDA_SHLVL -u CONDA_PREFIX_1 -u VIRTUAL_ENV PATH="$ORIG_PATH" \
            bash -c "source '$CONDA_BASE/etc/profile.d/conda.sh' && conda activate '$PYNMR_CONDA_ENV' && cd '$pynmr_dir' && python pynmr_main.py $profile_args"
        echo "[STARTED] $pynmr_dir: its window opens in ~20 s${PYNMR_PROFILE:+ on profile $PYNMR_PROFILE}"
        echo "          console: screen -r pynmr (detach: Ctrl-a d); log: logs/pynmr_live.log"
    fi
fi

if ((want_phoebus)); then
    step "8. Phoebus: the Panopticon and the archive viewer"
    # the Panopticon itself, not any Phoebus (archive_2's viewer is one too; Ben, PR #6)
    if pgrep -f "[p]anopticon_live.ini" >/dev/null; then echo "[UP] already open"; else
        # in a screen session so it outlives this terminal
        # Issue #9 (Ben, 2026-12-16): archive_2's viewer opens with it, as a tab in
        # the same Phoebus (its recorders' ports are in panopticon_live.ini)
        screen -dmS genesis-phoebus bash -c "cd '$ROOT' && java -jar '$PHOEBUS_JAR' -settings configs/phoebus/panopticon_live.ini -resource 'file://$ROOT/gui/genesis_panopticon.bob' -resource 'file://$ROOT/archive_2/gui/overview.bob' >> '$HOME/phoebus_live.log' 2>&1"
        echo "[STARTED] the Panopticon opens in ~20 s, with archive_2's viewer as a second tab"
    fi
fi

if ((want_microwaves)); then
    step "9. Microwaves"
    if running ioc-manager; then
        # Elena Long (2026-12-10): running is not the same as connected (after a
        # network drop the UCA IOC ran without the supply and the rest had exited)
        if microwave_health; then
            echo "[UP] the microwave stack is already running and connected"
        else
            echo "[WARN] the microwave stack is running, but not all of it (above)."
        fi
    elif screen -ls 2>/dev/null | grep -qE "[0-9]+\.mw_[a-z0-9_-]+[[:space:]]"; then
        echo "[WARN] microwave IOCs are running without their IOC manager:"
        screen -ls | grep -oE "mw_[a-z0-9_-]+" | sort -u | sed 's/^/         /'
        echo "       Clear them first: $ROOT/start_cooldown/microwave_clear.sh"
    else
        # Elena Long (2026-12-16): are the Pi's shims this copy's code?  Read-only;
        # prints the commands to update the Pi if not (a person runs them)
        bash ./start_cooldown/shims.sh check 2>&1 | sed 's/^/  /'
        echo "The microwave start checks the Vaunix shim (plug the Vaunix USB in first), sets the UCA"
        echo "to 5.0 V / 0.05 A / OVP 7.0 V / OCP 0.2 A, then asks you to type READY."
        read -r -p "Press Enter to start the microwaves now, or type skip: " ans
        if [[ "$ans" != "skip" ]]; then
            ./scripts/microwave_physical.sh start
        else
            echo "[SKIP] start later with: $ROOT/start_cooldown/start.sh (it fills in what is missing)"
        fi
    fi
fi

sig_result="not tried (--no-microwaves)"      # reported again at the very end
if ((want_microwaves)); then
    # Elena Long (2026-12-16): the optional SIG scope IOC (the microwave power
    # monitor; the Panopticon's SIG value and plot).  Ells: try to start it, but
    # if it fails, carry on with everything else.  It runs under the microwave
    # IOC manager, so it can only be asked for once that manager is up.
    step "10. SIG scope (optional)"
    sig_retry="$ROOT/scripts/genesisctl.sh mw-scope-start"
    if running mw_siglent_sds814x; then
        echo "[UP] already running"
        sig_result=up
    elif ! running ioc-manager; then
        echo "[SKIP] the microwave IOC manager is not running; start the SIG scope later with:"
        echo "       $sig_retry"
        sig_result="not tried (the microwave IOC manager is not running)"
    else
        timeout 60 ./scripts/genesisctl.sh mw-scope-start > logs/sig_scope_start.log 2>&1
        sig_rc=$?
        if ((sig_rc == 0)); then
            echo "[STARTED] SIG on the Panopticon fills in once the scope connects"
            echo "          check it with: $ROOT/scripts/genesisctl.sh mw-scope-status"
            sig_result=up
        else
            sig_result="FAILED to start (exit $sig_rc)"
            echo "[WARN] the SIG scope did not start (exit $sig_rc); everything else carries on."
            tail -3 logs/sig_scope_start.log | sed 's/^/       /'
            echo "       Log: $ROOT/logs/sig_scope_start.log.  Try again with: $sig_retry"
        fi
    fi
fi

step "Running now"
genesis_sessions | sed 's/^/  /'
"$PY" "$ROOT/archive_2/run.py" all status 2>&1 | sed 's/^/  archive_2 /'
echo
echo "Stop everything (and copy the data) with: $ROOT/start_cooldown/stop.sh"

# Elena Long (2026-12-16): whether the SIG scope worked, last, so it is not
# lost in the output above (Ells).  "Worked" means its IOC is talking to the
# scope (SIG_Comm_Status = 1), not only that a start was requested.
echo
if [[ "$sig_result" == up ]]; then
    sig_status="$(timeout 20 ./scripts/genesisctl.sh mw-scope-status 2>&1)"
    if grep -qE "^Comm_Status: 1(\.0)?[[:space:]]*$" <<<"$sig_status"; then
        echo "[OK]   SIG scope: WORKING (its IOC is talking to the scope)"
    else
        echo "[WARN] SIG scope: started, but NOT talking to the scope (yet); everything else is up."
        grep -E "^(Comm_Status|Data_Valid|Last_Error):" <<<"$sig_status" | sed 's/^/       /'
        echo "       Check again: $ROOT/scripts/genesisctl.sh mw-scope-status"
    fi
elif [[ "$sig_result" == FAILED* ]]; then
    echo "[WARN] SIG scope: $sig_result; everything else is up. Log: $ROOT/logs/sig_scope_start.log"
    echo "       Try again: $ROOT/scripts/genesisctl.sh mw-scope-start"
else
    echo "[NOTE] SIG scope: $sig_result.  Start it with: $ROOT/scripts/genesisctl.sh mw-scope-start"
fi

if ((archive_failed)); then
    echo
    echo "[FAIL] archive_2 did not start every recorder (step 6): data is NOT being recorded."
    exit 1
fi
