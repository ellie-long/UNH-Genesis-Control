#!/usr/bin/env bash
# Bring this copy of Genesis up to the newest version of its branch, from its
# origin (GitHub, or wherever it was cloned from).  Elena Long (2026-11-18).
#
#   update.sh
#
# start.sh edits two settings files in this copy every session (the LS455
# tesla_scale, and magnet writes, on unless --magnet-read-only).  Git will not
# update files with local changes, so those two are saved to a patch in your
# home folder and put back first; start.sh re-applies them.  Any other local
# change stops the update, untouched.
#
# Refuses while Genesis (live or simulated) is running here: stop it first.
# PyNMR may stay running: this changes only Genesis.
set -uo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
LOCAL_EDITS=(configs/target_physical/ls455/settings.yaml configs/magnet_physical/ips120/settings.yaml)

cd "$ROOT" || { echo "[FAIL] no Genesis repository at $ROOT (run setup.sh)"; exit 1; }

BRANCH="${GENESIS_BRANCH:-$(git branch --show-current)}"

busy="$(genesis_sessions)"               # PyNMR (session pynmr) may keep running
if [[ -n "$busy" ]]; then
    echo "[FAIL] Genesis (live or simulated) is running here ($(echo $busy)); stop it first:"
    echo "       $ROOT/start_cooldown/stop.sh   or   $ROOT/start_cooldown_sim/stop.sh"
    exit 1
fi

if ! git diff --quiet -- "${LOCAL_EDITS[@]}"; then
    patch="$HOME/genesis-local-edits-$(date +%Y%m%dT%H%M%S).patch"
    git diff -- "${LOCAL_EDITS[@]}" > "$patch"
    git checkout -- "${LOCAL_EDITS[@]}"
    echo "[OK]   this lab's two settings edits saved to $patch and put back (start.sh re-applies them)"
fi

other="$(git status --porcelain --untracked-files=no)"
if [[ -n "$other" ]]; then
    echo "[FAIL] other local changes in $ROOT; not updating:"
    echo "$other"
    exit 1
fi

old_req="$(git rev-parse -q HEAD:requirements.txt)"
if ! git fetch -q origin; then
    echo "[FAIL] cannot reach origin ($(git remote get-url origin))"
    exit 1
fi
if ! { git checkout -q "$BRANCH" && git merge -q --ff-only "origin/$BRANCH"; }; then
    echo "[FAIL] could not fast-forward $BRANCH to origin/$BRANCH; nothing else changed"
    exit 1
fi
echo "[OK]   now at $(git log --oneline -1)"

if [[ "$(git rev-parse -q HEAD:requirements.txt)" != "$old_req" ]]; then
    "$PY" -m pip install -q -r requirements.txt && echo "[OK]   Python requirements updated"
fi
