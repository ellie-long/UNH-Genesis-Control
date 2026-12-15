# Shared settings for start.sh, stop.sh and update.sh (sourced, not run).
# Elena Long (2026-11-18).
#
# Everything is worked out from where this repository is, so nothing here is
# tied to one computer.  The layout it expects (the lab's DAQ computer): two
# folders side by side in the home folder,
#
#     ~/UNH-Genesis-Control     this repository
#     ~/jlab_pynmr              PyNMR, run in its conda env pynmr312
#
# Optional overrides, in ~/.genesis-live.env or the environment:
#   GENESIS_ROOT      this repository (default: the folder this file is in, one up)
#   GENESIS_VENV      Genesis's Python environment (default: conda env genesis-p1,
#                     else ~/.venvs/genesis-p1)
#   PYNMR_DIR         PyNMR (default: jlab_pynmr next to this repository, else ~/jlab_pynmr)
#   PYNMR_CONDA_ENV   PyNMR's conda env (default pynmr312)
#   PYNMR_PROFILE     start PyNMR on this profile (default: none, PyNMR asks)
#   FITTER_MATERIAL   the online fitter's starting material (default d-butanol)
#   DATA_COPY_DIR     where stop.sh copies the data (default: the Windows home folder)

ROOT="${GENESIS_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ENV_FILE="${GENESIS_ENV_FILE:-$HOME/.genesis-live.env}"
# shellcheck disable=SC1090
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"
ORIG_PATH="$PATH"

# conda: from an activated shell, on the PATH, or in the usual install folders
find_conda() {
    local c
    for c in "${CONDA_EXE:-}" "$(command -v conda 2>/dev/null)" \
             "$HOME/miniconda3/bin/conda" "$HOME/anaconda3/bin/conda" "$HOME/miniforge3/bin/conda" \
             "$HOME/mambaforge/bin/conda" /opt/conda/bin/conda; do
        [[ -n "$c" && -x "$c" && "$c" == /* ]] && { echo "$c"; return 0; }
    done
    return 1
}
CONDA_BIN="$(find_conda || true)"
CONDA_BASE=""
[[ -n "$CONDA_BIN" ]] && CONDA_BASE="$(dirname "$(dirname "$CONDA_BIN")")"

# Genesis's Python: Utsav's scripts want `conda activate genesis-p1`
if [[ -z "${GENESIS_VENV:-}" ]]; then
    if [[ -n "$CONDA_BASE" && -x "$CONDA_BASE/envs/genesis-p1/bin/python" ]]; then
        GENESIS_VENV="$CONDA_BASE/envs/genesis-p1"
    else
        GENESIS_VENV="$HOME/.venvs/genesis-p1"
    fi
fi
VENV="$GENESIS_VENV"
PY="$VENV/bin/python"

# the simulation's Python (start_cooldown_sim): tools/sim_setup.sh's
# ~/.venvs/genesis-sim if there is one, else Genesis's own (it has all the sim needs)
if [[ -z "${GENESIS_SIM_VENV:-}" ]]; then
    if [[ -x "$HOME/.venvs/genesis-sim/bin/python" ]]; then GENESIS_SIM_VENV="$HOME/.venvs/genesis-sim"
    else GENESIS_SIM_VENV="$VENV"; fi
fi

# the same as `conda activate genesis-p1` for everything started from here
genesis_env() {
    export PATH="$VENV/bin:/usr/local/bin:/usr/bin:/bin"
    export CONDA_DEFAULT_ENV=genesis-p1 CONDA_PREFIX="$VENV"      # Utsav's scripts check these
}

PYNMR_CONDA_ENV="${PYNMR_CONDA_ENV:-pynmr312}"
find_pynmr() {
    local d
    for d in "${PYNMR_DIR:-}" "$(dirname "$ROOT")/jlab_pynmr" "$HOME/jlab_pynmr"; do
        [[ -n "$d" && -f "$d/pynmr_main.py" ]] && { echo "$d"; return 0; }
    done
    return 1
}

# PyNMR already running, whether start.sh started it (screen session pynmr)
# or someone ran it by hand (python pynmr_main.py, by any path or profile).
# Its session is not genesis-*: PyNMR is not part of Genesis, and the
# simulation's guard refuses every genesis-* session.
pynmr_running() {
    screen -ls 2>/dev/null | grep -qE "[0-9]+\.pynmr[[:space:]]" && return 0
    # the process itself must be Python running pynmr_main.py (any path, options
    # or profile); a shell or editor that merely mentions it doesn't count
    pgrep -f "^[^ ]*python[0-9.]*( -[^ ]+)* ([^ ]*/)?pynmr_main\.py( |$)" >/dev/null
}

# Genesis's own data folder (archive/data_paths.py: next to the repository)
genesis_data_root() {
    (cd "$ROOT" && "$PY" -c "from archive.data_paths import data_root; print(data_root())" 2>/dev/null)
}

# the microwave stack: which IOC is down or disconnected, and what to do
# (tools/microwave_health.py; read-only).  Exit 0 when all of it is connected.
microwave_health() {
    (cd "$ROOT" && "$PY" tools/microwave_health.py "$@")
}

# screen sessions of a running Genesis, live or simulated
genesis_sessions() {
    screen -ls 2>/dev/null | grep -oE "[0-9]+\.(genesis-[a-z0-9_-]+|ioc-manager|mw_[a-z0-9_-]+|cooldown-sim)" \
        | sed 's/^[0-9]*\.//' | sort -u
}
