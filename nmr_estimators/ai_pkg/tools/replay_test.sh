#!/usr/bin/env bash
# One-command integration test: UNH Genesis online fitter (unchanged) + this AI listener, replaying a recorded cool-down.
# usage: bash tools/replay_test.sh GENESIS_DIR DATA_RECORD_CSV [GENESIS_PYTHON] [quick|full]
#   GENESIS_DIR      folder of the UNH-Genesis-Control checkout
#   DATA_RECORD_CSV  e.g. data_record_2025-12-15-16.csv
#   GENESIS_PYTHON   python that has the Genesis requirements (default: python3)
# Output: replay_output/results_ai.csv plus logs.
set -uo pipefail
GEN=$(cd "${1:?GENESIS_DIR}" && pwd); DATA=$(cd "$(dirname "${2:?DATA_RECORD_CSV}")" && pwd)/$(basename "$2")
GPY=${3:-python3}; RUN=${4:-quick}
HERE=$(cd "$(dirname "$0")/.." && pwd); OUT=$HERE/replay_output; mkdir -p "$OUT"; rm -f "$OUT"/*
APY=${PYTHON:-$(command -v python)}
if $APY -c "import socket;socket.create_connection(('127.0.0.1',8778),1)" 2>/dev/null; then
  echo "port 8778 is already in use (another Genesis fitter?). Stop it first:  lsof -i :8778"; exit 1; fi
cleanup() { kill ${LPID:-} ${GPID:-} 2>/dev/null; }; trap cleanup EXIT
echo "1. starting Genesis online fitter (log: replay_output/genesis.log)"
(cd "$GEN" && exec $GPY -W ignore -m online_fitter.run --no-gui --mode equilibrium --material d-butanol) > "$OUT/genesis.log" 2>&1 & GPID=$!
for i in $(seq 90); do $APY -c "import socket;socket.create_connection(('127.0.0.1',8778),1)" 2>/dev/null && break; sleep 1; done
echo "2. starting AI listener (writes replay_output/results_ai.csv)"
(cd "$HERE" && exec $APY -W ignore -m unh_pol_estimator.listener --csv "$OUT/results_ai.csv" --idle-exit 20) > "$OUT/listener.log" 2>&1 & LPID=$!
sleep 4
[ "$RUN" = quick ] && ARGS="--start 690 --limit 400" || ARGS=""
echo "3. replaying sweeps into Genesis ($RUN)"
(cd "$GEN" && $GPY -W ignore -m online_fitter.mock_labview_client --path "$DATA" --rate 0 $ARGS) > "$OUT/replay.log" 2>&1
tail -1 "$OUT/replay.log"
echo "4. waiting for the AI listener to finish"
wait $LPID
$APY - "$OUT/results_ai.csv" <<'PY'
import sys, pandas as pd
d = pd.read_csv(sys.argv[1]); ok = d[d.ok.astype(str) == "True"]
print(f"   AI results: {len(d)} sweeps, {len(ok)} with valid P")
for m, g in ok.groupby("readout_mode"):
    print(f"   {m}: P from {g.P_pct.min():.1f} to {g.P_pct.max():.1f} %, last = {g.P_pct.iloc[-1]:.2f} +- {g.sigma_all_pp.iloc[-1]:.2f} %")
PY
echo "done: replay_output/results_ai.csv"
