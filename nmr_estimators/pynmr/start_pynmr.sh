#!/usr/bin/env bash
# PyNMR neural_net listener on 127.0.0.1:8780: AI v1.9.0 (results on 8793) and, in its own process via relay 8781, V4.5.1 (results on 8792).
# Also logs the Genesis online fitter's own P_fit from its publish stream 8778 when Genesis is running (read-only).
# usage: bash start_pynmr.sh [--replay all|operating|phase|FILE.jsonl|data_record.csv [--rate sweeps/s]] [--no-plot] [--port 8780] [--genesis-port 8778 | --no-genesis]
# --replay also streams the recorded UNH sweeps to this listener and to the Genesis online fitter (8777), as PyNMR would.
# Send-only link: nothing is written back to PyNMR. Ctrl-C stops it and writes runs/<stamp>/compare_pynmr.png.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PLOT=1; PORT=8780; GPORT=8778; REPLAY=""; RATE=0
while [ $# -gt 0 ]; do
  case $1 in
    --no-plot) PLOT=""; shift;;
    --replay) REPLAY=$2; shift 2;;
    --rate) RATE=$2; shift 2;;
    --port) PORT=$2; shift 2;;
    --genesis-port) GPORT=$2; shift 2;;
    --no-genesis) GPORT=""; shift;;
    -h|--help) sed -n 2,6p "$0"; exit 0;;
    *) echo "unknown option $1"; exit 1;;
  esac
done
PY=${PYTHON:-python3}
EST="$HERE"; [ -d "$EST/ai_v1.9.0" ] || EST="$HERE/../dev_v19"
[ -d "$EST/ai_v1.9.0" ] || { echo "[pynmr] ai_v1.9.0 / v4.5.x folders not found next to this script"; exit 1; }
$PY -c "import unh_pol_estimator, torch" 2>/dev/null || { echo "[pynmr] UNH AI not installed for $PY: install the UNH AI package (unh_pol_estimator) and torch first"; exit 1; }
if command -v lsof >/dev/null; then
  for p in "$PORT" 8781 8792 8793; do
    old=$(lsof -ti tcp:"$p" -sTCP:LISTEN 2>/dev/null)
    [ -n "$old" ] && { echo "[pynmr] stopping old process on port $p"; kill $old 2>/dev/null; }
  done
  sleep 1
fi
STAMP=$(date +%Y-%m-%d_%H%M%S); R="$HERE/runs/pynmr_$STAMP"; mkdir -p "$R"; PIDS=()
cleanup() {
  [ ${#PIDS[@]} -gt 0 ] && kill "${PIDS[@]}" 2>/dev/null; sleep 1
  echo "[pynmr] listener stopped. Results in $R"
  if $PY "$HERE/compare_pynmr.py" "$R"; then
    [ -n "$PLOT" ] && command -v open >/dev/null && open "$R/compare_pynmr.png" "$R/speed_pynmr.png"
  fi
  PIDS=()
}
trap 'trap - EXIT; cleanup; exit 0' INT TERM
trap cleanup EXIT
$PY -u -W ignore "$HERE/pynmr_nn_listener.py" --only ai --port "$PORT" --relay-port 8781 --out "$R" > "$R/listener.log" 2>&1 & PIDS+=($!)
until grep -q "listening on" "$R/listener.log" 2>/dev/null; do
  kill -0 "${PIDS[0]}" 2>/dev/null || { echo "[pynmr] listener failed:"; tail -n 20 "$R/listener.log"; exit 1; }; sleep 1
done
$PY -u -W ignore "$HERE/pynmr_nn_listener.py" --only v45 --follow 8781 --out "$R" > "$R/v45.log" 2>&1 & PIDS+=($!)
if [ -n "$GPORT" ]; then
  $PY -u -W ignore "$HERE/pynmr_nn_listener.py" --genesis-tap "$GPORT" --out "$R" > "$R/genesis.log" 2>&1 & PIDS+=($!)
fi
echo "[pynmr] listening on 127.0.0.1:$PORT for PyNMR (V4.5.1 -> 8792, AI v1.9.0 -> 8793) -> $R"
if [ -n "$PLOT" ]; then
  $PY -u -W ignore "$HERE/live_compare.py" --run "$R" > "$R/plot.log" 2>&1 & PIDS+=($!)
  echo "[pynmr] live plot window started (it may open behind Terminal: Cmd-Tab)"
fi
if [ -n "$REPLAY" ]; then
  case $REPLAY in
    all) RF="$HERE/streams/unh_all_2025-12-15-16.jsonl";;
    operating|phase) RF="$HERE/streams/unh_$REPLAY.jsonl";;
    *) RF=$REPLAY;;
  esac
  FROMREC=""; case $RF in *.csv) FROMREC="--from-record";; esac
  if [ ! -f "$RF" ]; then
    echo "[pynmr] $RF not found. The recorded UNH sweeps are not in the repository; convert a LabVIEW/Genesis data_record CSV once with"
    echo "        $PY $HERE/pynmr_replay.py data_record_2025-12-15-16.csv --from-record --save-jsonl $HERE/streams/unh_all_2025-12-15-16.jsonl --port 0"
    echo "        or pass the CSV directly: --replay data_record_2025-12-15-16.csv"
    RF=""
  fi
fi
if [ -n "$REPLAY" ] && [ -n "$RF" ]; then
  sleep 3
  echo "[pynmr] streaming $(basename "$RF") ($([ "$RATE" = 0 ] && echo "full speed" || echo "$RATE sweeps/s")) to AI/V4.5.1 (8780) and the Genesis online fitter (8777)"
  $PY -u "$HERE/pynmr_replay.py" "$RF" $FROMREC --port "$PORT" --genesis-port 8777 --run "$R" --rate "$RATE"
fi
touch "$R/genesis.log"; tail -f "$R/listener.log" "$R/v45.log" "$R/genesis.log" & PIDS+=($!)
wait "${PIDS[0]}"
