#!/usr/bin/env bash
# Are the microwave Pi's two shims the code in this copy of Genesis?  Elena Long
# (2026-12-16, after Ben's PR #8).  The Pi does not update itself: update.sh
# brings new shim code to this computer only, and someone must copy it to the
# Pi.  This script only LOOKS (read-only, over ssh) and prints the commands to
# bring the Pi up to date; it never runs them.  Deploying is a person's call
# (never while the liquid helium is in unless Ells says so).
#
#   shims.sh check       compare both shims on the Pi with this copy
#   shims.sh commands    print the update commands without looking
#
#   Vaunix shim  (Lab Brick, port 1701): ~/vaunix_shim on the Pi, the user's
#                systemd service vaunix-shim.service.  The microwave start
#                refuses to run unless the Pi's vaunix_shim.py matches.
#   Robot shim   (PCL602, port 1702): /opt/pcl602_shim (the service's
#                WorkingDirectory), the system service pcl602-shim.service.
#                Nothing else checks it, so this only warns.
#
# Exits 0 when everything matches, 1 when something on the Pi is out of date,
# 2 when the Pi cannot be reached (nothing was checked).
set -uo pipefail

ROOT="${GENESIS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
PI="unhpoltarg@${MW_PI_HOST:-192.168.1.23}"
SSH=(ssh -o BatchMode=yes -o ConnectTimeout=8)
VAUNIX_DIR=/home/unhpoltarg/vaunix_shim
ROBOT_DEFAULT_DIR=/opt/pcl602_shim

# the robot shim's code: every .py the Pi runs (not tests, not config.json,
# which holds the Pi's own serial path and limits)
robot_files() {
    local f
    for f in "$ROOT"/tools/pcl602_shim/*.py; do
        case "$(basename "$f")" in test_*|check_*) ;; *) basename "$f" ;; esac
    done
}

vaunix_commands() {
    cat <<EOF
  # Vaunix shim: copy the code, then restart its (user) service
  scp '$ROOT/tools/vaunix_shim/vaunix_shim.py' $PI:$VAUNIX_DIR/vaunix_shim.py
  ssh $PI 'cat > "\$(systemctl --user show -P FragmentPath vaunix-shim.service)"' < '$ROOT/tools/vaunix_shim/vaunix-shim.service'
  ssh $PI 'systemctl --user daemon-reload && systemctl --user restart vaunix-shim.service && sleep 3 && systemctl --user --no-pager status vaunix-shim.service | head -5'
EOF
}

robot_commands() {
    local dir="${1:-$ROBOT_DEFAULT_DIR}" files
    files="$(robot_files | sed "s|^|'$ROOT/tools/pcl602_shim/|; s|$|'|" | tr '\n' ' ')"
    cat <<EOF
  # Robot shim: copy the code (config.json and the service file stay as they are
  # on the Pi), then restart it; asks for the Pi's sudo password
  ssh $PI 'mkdir -p /tmp/pcl602_update'
  scp $files$PI:/tmp/pcl602_update/
  ssh -t $PI 'sudo install -m 644 /tmp/pcl602_update/*.py $dir/ && sudo systemctl restart pcl602-shim && sleep 3 && systemctl --no-pager status pcl602-shim | head -5'
EOF
}

if [[ "${1:-}" == commands ]]; then
    echo "To update the microwave Pi's shims from $ROOT:"
    vaunix_commands
    robot_commands
    exit 0
fi
[[ "${1:-check}" == check ]] || { echo "usage: $0 [check|commands]"; exit 2; }

# One read-only visit to the Pi: each file's sha256, the Vaunix unit file's,
# and the robot service's folder.  Lines: "<shim> <file> <sha256>",
# "vaunix UNIT <sha256>", "robot DIR <path>".
remote="$("${SSH[@]}" "$PI" "bash -s" 2>/dev/null <<EOF
cd $VAUNIX_DIR 2>/dev/null && echo "vaunix vaunix_shim.py \$(sha256sum vaunix_shim.py 2>/dev/null | cut -d' ' -f1)"
u="\$(systemctl --user show -P FragmentPath vaunix-shim.service 2>/dev/null)"
[ -n "\$u" ] && echo "vaunix UNIT \$(sha256sum "\$u" | cut -d' ' -f1)"
d="\$(systemctl show -P WorkingDirectory pcl602-shim.service 2>/dev/null)"
d="\${d:-$ROBOT_DEFAULT_DIR}"
echo "robot DIR \$d"
for f in $(robot_files | tr '\n' ' '); do echo "robot \$f \$(sha256sum "\$d/\$f" 2>/dev/null | cut -d' ' -f1)"; done
EOF
)"
if [[ -z "$remote" ]]; then
    echo "[SKIP] cannot reach the microwave Pi ($PI) without a password; shims not checked."
    echo "       To update them by hand: $0 commands"
    exit 2
fi

stale=0
pi_value() { awk -v s="$1" -v k="$2" '$1 == s && $2 == k { print $3 }' <<<"$remote"; }
here_sha() { sha256sum "$1" | cut -d' ' -f1; }

# Vaunix: the code must match (the microwave start refuses otherwise)
v_bad=()
[[ "$(pi_value vaunix vaunix_shim.py)" == "$(here_sha "$ROOT/tools/vaunix_shim/vaunix_shim.py")" ]] \
    || v_bad+=(vaunix_shim.py)
[[ "$(pi_value vaunix UNIT)" == "$(here_sha "$ROOT/tools/vaunix_shim/vaunix-shim.service")" ]] \
    || v_bad+=(vaunix-shim.service)
if ((${#v_bad[@]})); then
    stale=1
    echo "[OUT OF DATE] Vaunix shim on the Pi differs from this copy: ${v_bad[*]}"
    echo "              (the microwave start refuses to run until vaunix_shim.py matches)"
    vaunix_commands
else
    echo "[OK]   Vaunix shim on the Pi matches this copy"
fi

# Robot: every code file; config.json and the unit file are the Pi's own
r_dir="$(pi_value robot DIR)"
r_bad=()
while read -r f; do
    [[ "$(pi_value robot "$f")" == "$(here_sha "$ROOT/tools/pcl602_shim/$f")" ]] || r_bad+=("$f")
done < <(robot_files)
if ((${#r_bad[@]})); then
    stale=1
    echo "[OUT OF DATE] robot shim on the Pi ($r_dir) differs from this copy: ${r_bad[*]}"
    echo "              (it still runs, on the Pi's older code)"
    robot_commands "$r_dir"
else
    echo "[OK]   robot shim on the Pi matches this copy"
fi
exit "$stale"
