#!/usr/bin/env bash
# Start the companion P estimators (V4.4 and/or UNH AI) beside a running Genesis online fitter.
# usage: bash nmr_estimators/start_nmr_estimators.sh [--v44-only | --ai-only] [--no-plot] [--genesis-port 8778]
# Read-only: they subscribe to the Genesis fit publish stream and send nothing back to Genesis.
# Results: nmr_estimators/runs/{v44,ai}_<date_time>.csv and .log.  Ctrl-C stops the estimators only.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
V44=1; AI=1; PLOT=1; GPORT=8778
while [ $# -gt 0 ]; do
  case $1 in
    --v44-only) AI=""; shift;;
    --ai-only) V44=""; shift;;
    --no-plot) PLOT=""; shift;;
    --genesis-port) GPORT=$2; shift 2;;
    -h|--help) sed -n 2,5p "$0"; exit 0;;
    *) echo "unknown option $1"; exit 1;;
  esac
done
PY=${PYTHON:-python3}
if [ -n "$AI" ] && ! $PY -c "import unh_pol_estimator" 2>/dev/null; then
  echo "[nmr] UNH AI not installed for $PY: run  $PY -m pip install -r $HERE/requirements-ai.txt"; exit 1
fi
mkdir -p "$HERE/runs"; STAMP=$(date +%Y-%m-%d_%H%M%S); PIDS=()
cleanup() { [ ${#PIDS[@]} -gt 0 ] && kill "${PIDS[@]}" 2>/dev/null; echo "[nmr] estimators stopped (Genesis untouched). Results in $HERE/runs/*_$STAMP.csv"; }
trap cleanup EXIT INT TERM
echo "[nmr] waiting for the Genesis publish stream on 127.0.0.1:$GPORT ..."
n=0
until $PY -c "import socket,sys;socket.create_connection(('127.0.0.1',int(sys.argv[1])),1)" "$GPORT" 2>/dev/null; do
  n=$((n+1)); [ $((n % 30)) -eq 0 ] && echo "[nmr] still waiting for Genesis ($n s)"; sleep 1
done
echo "[nmr] Genesis is up"
if [ -n "$V44" ]; then
  (cd "$HERE/v44" && exec $PY -u -W ignore -m v43_online.listener --port "$GPORT" --csv "$HERE/runs/v44_$STAMP.csv") > "$HERE/runs/v44_$STAMP.log" 2>&1 &
  PIDS+=($!); echo "[nmr] V4.4 listener: runs/v44_$STAMP.csv, result stream 127.0.0.1:8790"
fi
if [ -n "$AI" ]; then
  $PY -u -W ignore -m unh_pol_estimator.listener --port "$GPORT" --csv "$HERE/runs/ai_$STAMP.csv" > "$HERE/runs/ai_$STAMP.log" 2>&1 &
  PIDS+=($!); echo "[nmr] UNH AI listener: runs/ai_$STAMP.csv, result stream 127.0.0.1:8791"
fi
sleep 3
for p in ${PIDS[@]+"${PIDS[@]}"}; do kill -0 "$p" 2>/dev/null || { echo "[nmr] a listener failed:"; tail -n 20 "$HERE"/runs/*_$STAMP.log; exit 1; }; done
if [ -n "$PLOT" ]; then
  if [ -n "$V44" ]; then (cd "$HERE/v44" && exec $PY -u -W ignore tools/live_plot.py) > "$HERE/runs/plot_v44_$STAMP.log" 2>&1 & PIDS+=($!); fi
  if [ -n "$AI" ]; then
    PARGS=(); [ -z "$V44" ] && PARGS=(--ai-only)
    $PY -u -W ignore -m unh_pol_estimator.live_plot ${PARGS[@]+"${PARGS[@]}"} > "$HERE/runs/plot_ai_$STAMP.log" 2>&1 & PIDS+=($!)
  fi
  echo "[nmr] live plot window(s) started"
fi
echo "[nmr] running; Ctrl-C to stop the estimators"
wait "${PIDS[0]}"
