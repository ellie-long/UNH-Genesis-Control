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
#
# Updates the elong branch (GENESIS_BRANCH picks another), switching to it if
# this copy is on a different one.  It finishes with [OK] only when this copy
# is exactly the branch's newest commit on origin; anything else is a [FAIL]
# and exit 1 (Issue #7, Ben: it said "now at" a commit while the copy was
# still behind).
set -uo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
LOCAL_EDITS=(configs/target_physical/ls455/settings.yaml configs/magnet_physical/ips120/settings.yaml)

cd "$ROOT" || { echo "[FAIL] no Genesis repository at $ROOT (run setup.sh)"; exit 1; }

BRANCH="${GENESIS_BRANCH:-elong}"
current="$(git branch --show-current)"
echo "[..]   updating $ROOT to the newest $BRANCH from $(git remote get-url origin 2>/dev/null || echo '(no origin)')"
if [[ "$current" != "$BRANCH" ]]; then
    echo "[NOTE] this copy is on ${current:-no branch (a detached commit)}, not $BRANCH: switching it to $BRANCH"
    echo "       (to update ${current:-it} instead: GENESIS_BRANCH=${current:-<branch>} $0)"
fi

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
    echo "[FAIL] NOT UPDATED: other local changes in $ROOT:"
    echo "$other"
    echo "       Put them on GitHub, or set them aside with  git -C $ROOT stash  and run this again."
    exit 1
fi

old_req="$(git rev-parse -q HEAD:requirements.txt)"
old_head="$(git rev-parse HEAD)"
# fetch this branch by name, whatever fetch settings the clone was made with
if ! git fetch -q origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"; then
    echo "[FAIL] NOT UPDATED: cannot fetch $BRANCH from origin ($(git remote get-url origin 2>/dev/null))"
    exit 1
fi
if ! { git checkout -q "$BRANCH" && git merge -q --ff-only "origin/$BRANCH"; }; then
    echo "[FAIL] NOT UPDATED: could not fast-forward $BRANCH to origin/$BRANCH; nothing else changed"
    exit 1
fi

# the check that matters: this copy is now exactly origin's newest commit
now="$(git branch --show-current)"
if [[ "$now" != "$BRANCH" || "$(git rev-parse HEAD)" != "$(git rev-parse "origin/$BRANCH")" ]]; then
    behind="$(git rev-list --count "HEAD..origin/$BRANCH" 2>/dev/null || echo '?')"
    ahead="$(git rev-list --count "origin/$BRANCH..HEAD" 2>/dev/null || echo '?')"
    echo "[FAIL] NOT UP TO DATE: $ROOT is on ${now:-a detached commit} at $(git log --oneline -1)"
    echo "       origin/$BRANCH is at $(git log --oneline -1 "origin/$BRANCH")"
    echo "       ($behind commits behind, $ahead local commits not on origin)"
    exit 1
fi
echo "[OK]   up to date: $BRANCH = origin/$BRANCH, $(git log --oneline -1)"

# Elena Long (2026-12-16): the microwave Pi's shims do not update themselves.
# Say so when this update brought new shim code, and how to put it on the Pi
# (shims.sh only looks and prints the commands; it never changes the Pi).
shims_changed="$(git diff --name-only "$old_head" HEAD -- tools/vaunix_shim tools/pcl602_shim 2>/dev/null \
                 | grep -vE '/(test_[^/]*|README\.md)$')"
if [[ -n "$shims_changed" ]]; then
    echo "[NOTE] this update changed the microwave Pi's shim code, which the Pi does not get by itself:"
    echo "$shims_changed" | sed 's/^/         /'
    echo "       See what the Pi runs, with the commands to update it:  $ROOT/start_cooldown/shims.sh check"
fi

if [[ "$(git rev-parse -q HEAD:requirements.txt)" != "$old_req" ]]; then
    if "$PY" -m pip install -q -r requirements.txt; then
        echo "[OK]   Python requirements updated"
    else
        echo "[FAIL] the code is updated, but  $PY -m pip install -r requirements.txt  failed"
        exit 1
    fi
fi
exit 0
