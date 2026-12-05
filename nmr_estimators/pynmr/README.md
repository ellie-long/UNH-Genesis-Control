# PyNMR stream: AI v1.9.0 and V4.5.1 beside the Genesis online fitter

PyNMR (`unhpoltarg/jlab_pynmr`, branch `unh`, `unh/data_streamer.yaml`) sends every sweep as one CRLF-terminated JSON line to
two loopback destinations: the Genesis online fitter (`fitter`, 127.0.0.1:8777, request/reply) and the send-only
`neural_net` destination (127.0.0.1:8780). This folder is the `neural_net` side. Nothing is sent back to PyNMR or Genesis.

| Process | Input | Result stream | Output |
|---|---|---|---|
| AI v1.9.0 (`ai_v1.9.0/`, simulation-trained, needs `unh_pol_estimator` from `../ai_pkg`) | 8780 | 127.0.0.1:8793 | `runs/pynmr_*/ai19.csv` |
| V4.5.1 (`v4.5.1/`, physics fit; own process, relayed on 8781) | 8781 | 127.0.0.1:8792 | `runs/pynmr_*/v45.csv` |
| Genesis `P_fit` | its reply on 8777 (or its publish stream 8778) | – | `runs/pynmr_*/genesis_reply.csv` |

The estimators are calibrated for the UNH 2025-12 d-butanol grid (451 points, 31.5–31.9 MHz). Events on another grid
(for example PyNMR's 512-point 5 T simulator) are rejected with `GRID_NPTS_MISMATCH`; nothing is resampled.

## Install (once, from the repository root)
```bash
python3 -m pip install numpy scipy pyqtgraph PyQt5 matplotlib
python3 -m pip install -r nmr_estimators/requirements-ai.txt
```

## Run: AI and V4.5.1 overlaid in the Genesis GUI
Tab 1, Genesis GUI with live AI v1.9.0 (green) and V4.5.1 (yellow) readouts and Polarizations curves (Genesis code is not modified;
the wrapper adds read-only subscribers to 8793 and 8792):
```bash
python3 nmr_estimators/pynmr/genesis_overlay.py --mode equilibrium
```
Tab 2, the `neural_net` listener (AI + V4.5.1):
```bash
bash nmr_estimators/pynmr/start_pynmr.sh --no-plot
```
Then start PyNMR; it streams to 8777 and 8780 itself. Without `--no-plot`, a separate comparison window also opens.
Ctrl-C in tab 2 writes `compare_pynmr.png` and `speed_pynmr.png` into the run folder.

## Replay recorded sweeps instead of PyNMR
Recorded UNH sweeps are not in the repository. Convert a LabVIEW/Genesis `data_record` CSV once into PyNMR events:
```bash
python3 nmr_estimators/pynmr/pynmr_replay.py data_record_2025-12-15-16.csv --from-record --save-jsonl nmr_estimators/pynmr/streams/unh_all_2025-12-15-16.jsonl --port 0
```
Then stream them to the listener and to Genesis (8777) as PyNMR would, here at 10 sweeps/s:
```bash
bash nmr_estimators/pynmr/start_pynmr.sh --replay all --rate 10 --no-plot
```
`--replay FILE.jsonl` or `--replay data_record.csv` also work; without `--rate` all sweeps are sent at once.

## Tests
```bash
cd nmr_estimators/pynmr/v4.5.1 && python3 -m pytest -q tests
```

## Speed and agreement (2,337 recorded UNH sweeps, Linux VM, burst replay)
| | AI v1.9.0 | Genesis online fit | V4.5.1 |
|---|---:|---:|---:|
| time until every sweep has P | 15 s | 29 s | 18 min |
| compute per sweep (median) | 5.4 ms | – | 362 ms |

AI v1.9.0 − V4.5.1: Operating −0.12 ± 0.45 pp, Phase +0.75 ± 2.89 pp. No TE measurement exists, so agreement on real sweeps
is consistency, not accuracy. Known-P simulation results are in `ai_v1.9.0/validation_round3.json`.
