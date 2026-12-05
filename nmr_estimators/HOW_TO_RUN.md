# How to run the companion NMR estimators (V4.4 and UNH AI) beside Genesis

This guide takes you from a fresh clone to three live P values per sweep: Genesis `P_fit`, V4.4 and the UNH AI.
The estimators only **read** Genesis's published fit stream. They never send anything to Genesis or the hardware.
Every command block below can be pasted as is into bash or zsh (macOS or Linux).

You need Python 3.9 or newer and git. Commands use `python3`; on Windows use `python`.

## 1. Get the code (once)

```bash
git clone https://github.com/churamani2030dev/UNH-Genesis-Control.git UGC_fork
cd UGC_fork
git checkout feature/nmr-companion-estimators
```

To update later:

```bash
cd UGC_fork
git pull origin feature/nmr-companion-estimators
```

## 2. Install (once)

Genesis GUI and the two estimators:

```bash
python3 -m pip install numpy scipy pyqtgraph PyQt5
python3 -m pip install -r nmr_estimators/v44/requirements.txt
python3 -m pip install --force-reinstall --no-deps --no-cache-dir -r nmr_estimators/requirements-ai.txt
python3 -m pip install -r nmr_estimators/requirements-ai.txt
```

The third line makes sure pip installs the pinned AI version even if an older copy is cached.
On a lab PC where the full Genesis environment is already installed, only the last three lines are needed.
On Python 3.9, do not install the top-level `requirements.txt`; it pins a SciPy that needs a newer Python.

Check:

```bash
python3 -c "import unh_pol_estimator as u; print('UNH AI', u.__version__)"
python3 -c "import pyqtgraph, PyQt5; print('Genesis GUI ok')"
```

Warnings such as "scripts ... not on PATH" or "a new pip version is available" are harmless.

## 3. Run beside a live Genesis (at the experiment)

Always run from the `UGC_fork` folder.

**Terminal 1, Genesis** (as usual; the publish stream on port 8778 is on by default):

```bash
cd UGC_fork
python3 -m online_fitter.run --mode equilibrium
```

**Terminal 2, the estimators** (start it any time; it waits until Genesis is up):

```bash
cd UGC_fork
bash nmr_estimators/start_nmr_estimators.sh
```

It prints `Genesis is up`, starts both listeners and opens two plot windows:

| Window | Top panel | Bottom panel |
|---|---|---|
| V4.4 | V4.4 P (Operating, Phase) and Genesis `P_fit` | V4.4 − `P_fit` |
| UNH AI | UNH AI P with its ±σ band, V4.4 and `P_fit` | AI − V4.4 and `P_fit` − V4.4 |

On a Mac the plot windows may open behind others; click the Python icon in the Dock.
**Ctrl-C in terminal 2 stops only the estimators**; Genesis keeps running.

Options:

| Option | Effect |
|---|---|
| `--v44-only` | run only V4.4 |
| `--ai-only` | run only the UNH AI |
| `--no-plot` | no plot windows, CSV output only |
| `--genesis-port N` | Genesis publish port if not 8778 |

## 4. Hole burning (ssRF)

Before burning, select **ssRF / holeburn** in the Genesis window, and **Equilibrium spin-up** again afterwards.
Genesis then tags the burnt sweeps and the AI uses its hole-burnt network (CSV column `model_used = holeburnt`).
Without the tag the AI treats a burnt sweep as equilibrium.
Genesis's own ssRF fit needs an equilibrium reference: click **Update Constants** on equilibrium sweeps first.

## 5. Try it without hardware (replay a recorded cool-down)

Genesis can replay a recorded `data_record_*.csv`. No data files are included in this repository; ask the
NMR group for one (the tests below used `data_record_2025-12-15-16.csv`).

Start terminals 1 and 2 as in step 3, then in **terminal 3**:

```bash
cd UGC_fork
F=/full/path/to/data_record_2025-12-15-16.csv
python3 -m online_fitter.mock_labview_client --path "$F" --rate 5
```

On a Mac you can find the file with `mdfind -name data_record_2025-12-15-16.csv`.
`--rate` is sweeps per second; `--start N --limit M` replays rows N to N+M−1 only.
Every new terminal tab starts in your home folder, so run `cd UGC_fork` (e.g. `cd ~/Downloads/UGC_fork`) in each one first.
For a longer view, e.g. `--rate 5 --start 1000 --limit 1000` (about 3.5 min) covers the polarized Operating sweeps, the switch to Phase at row 1744 and the start of the burn; `--start 0 --limit 2200` replays the whole file.
To see only the UNH AI next to the Genesis online fit, start terminal 2 with `bash nmr_estimators/start_nmr_estimators.sh --ai-only`: the plot then shows AI P ± σ and Genesis `P_fit`, and AI − `P_fit` below.
Do not add `--polarization-only` for this file: its rows are marked Tuning/Baseline, so that flag sends 0 sweeps.
In the 2025-12-15/16 file the ssRF burn is rows 1744–2171 (about 03:01–03:30); select ssRF in Genesis before it.

### Quick hole-burn demo (about 4 minutes)

Use three terminal tabs, in this order.

**Tab 1, Genesis** (wait for its window):

```bash
cd UGC_fork
python3 -m online_fitter.run --mode equilibrium
```

**Tab 2, the estimators** (wait for the two plot windows):

```bash
cd UGC_fork
bash nmr_estimators/start_nmr_estimators.sh
```

**Tab 3, the replay**, starting shortly before the burn:

```bash
cd UGC_fork
F=/full/path/to/data_record_2025-12-15-16.csv
python3 -m online_fitter.mock_labview_client --path "$F" --rate 3 --start 1500
```

Then in the Genesis window:

1. Click **Update Constants** right away, while equilibrium sweeps arrive.
2. At about replay line `[230]`, click **ssRF / holeburn**. The burn starts at line `[245]` (03:01:32), and the lines then show `fit=ssRF`.
3. At about line `[673]` (03:30), click **Equilibrium spin-up**.

During the burn the AI uses its hole-burnt network (`model_used = holeburnt` in `runs/ai_*.csv`). V4.4 reads about 1 pp above the AI, with one or two outliers at the start of the strong burn.
This shows that the switching works. It does not show which estimator is right on real data.

## 5b. Known-truth demo: which estimator is right?

Real data has no known P, so the replay can only show whether the estimators agree. This demo runs V4.4 and the UNH AI on simulated UNH sweeps (in `demo_sim/`, simulation only) whose P is known exactly, and prints each one's error. It needs no Genesis and takes about 1–2 minutes:

```bash
cd UGC_fork
python3 nmr_estimators/tools/truth_demo.py
```

It prints an RMS-error table (equilibrium and hole-burnt sweeps, Operating and Phase), counts wrong signs for small P, opens a plot of estimate − true P, and saves both in `runs/truth_demo_*.csv` / `.png`. Use `--n 100` for more sweeps (slower), `--no-plot` for the table only.
The equilibrium set has a random circuit setup for every sweep. V4.4 is at its best when the setup is exactly known, which this demo does not test.

## 6. Output

Each run writes to `nmr_estimators/runs/` (not tracked by git), with a date-time stamp:

| File | Content |
|---|---|
| `ai_<stamp>.csv` | one row per sweep: `P_pct`, `sigma_all_pp` and the per-class σ (`noise`, `setup`, `eta`, `gain`, `covariate`, `qviol`, `holeburn`), `model_used`, flags, `genesis_P_fit` |
| `v44_<stamp>.csv` | one row per sweep: V4.4 P, its uncertainty, fit quality, Genesis `P_fit` |
| `*_<stamp>.log` | listener and plot logs; look here first if something fails |

Other programs can also read the results live on `127.0.0.1:8790` (V4.4) and `127.0.0.1:8791` (AI).

## 7. Troubleshooting

| Message | Cause and fix |
|---|---|
| `No module named 'online_fitter'` | not in the `UGC_fork` folder: `cd UGC_fork` |
| `No module named 'pyqtgraph'` | `python3 -m pip install pyqtgraph PyQt5`, or run Genesis with `--no-gui` |
| `UNH AI not installed for python3` | run the install lines of step 2 with the same `python3` |
| AI version is not the pinned one | rerun the `--force-reinstall` line of step 2 |
| `waiting for the Genesis publish stream` | normal until Genesis is running |
| `Connection refused` from the replay | Genesis (terminal 1) is not running yet |
| `OSError: [Errno 48] Address already in use` in `runs/*.log` | listeners from an earlier start still hold 8790/8791 (closing a plot window does not stop them): `kill $(lsof -tiTCP:8790 -sTCP:LISTEN) $(lsof -tiTCP:8791 -sTCP:LISTEN)`, then start again |
| plot windows do not appear | they may be behind other windows: Mission Control (F3), or Cmd-Tab to Python then Cmd-` |
| plot shows only a few minutes | only the sweeps sent so far are drawn; a replay of M sweeps at `--rate R` takes M/R seconds, and restarting the listeners drops what was already sent |
| something is still running from before | `ps -axo pid,command \| grep -E "online_fitter\|listener\|live_plot" \| grep -v grep`, then `kill` those PIDs |
| `done: sent 0 sweeps` | remove `--polarization-only` |
| `ssRF needs an equilibrium reference` | click Update Constants on equilibrium sweeps before switching to ssRF |

## 8. Offline tests (no hardware, no data)

```bash
cd UGC_fork/nmr_estimators/v44
python3 -m pytest -q tests
```

## What the numbers mean

AI–V4.4 agreement on real sweeps shows consistency, not accuracy; there is no known P without a TE measurement.
Accuracy comes from simulation with known P (AI repository, `docs/VALIDATION.md`). Without TE the absolute
scale is known to about 1–2 % of P. Architecture, ports and limits: `README.md`; sources and versions: `SOURCES.md`.
