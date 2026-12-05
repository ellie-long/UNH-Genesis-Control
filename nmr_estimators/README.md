# Companion NMR polarization estimators (optional, read-only)

Two independent estimators of the deuteron vector polarization P run beside the Genesis online fitter.
They subscribe to its fit publish stream (`127.0.0.1:8778`, on by default) and do not change Genesis, its
fit, or any hardware. Each sweep then has three P values: Genesis `P_fit`, V4.4, and the UNH AI.

| Estimator | Method | Output | Result stream |
|---|---|---|---|
| V4.4 (`v44/`) | per-sweep physics fit of the Q-meter circuit and two-site d-butanol lineshape | `runs/v44_*.csv` | 127.0.0.1:8790 |
| UNH AI (`unh_pol_estimator`) | neural networks trained only on simulated sweeps with known P; separate hole-burnt network on ssRF sweeps | `runs/ai_*.csv` | 127.0.0.1:8791 |

**PyNMR stream with AI v1.9.0 and V4.5.1, overlaid in the Genesis GUI: [pynmr/README.md](pynmr/README.md).**

**Step-by-step guide with all commands (install, run, replay, ssRF, troubleshooting): [HOW_TO_RUN.md](HOW_TO_RUN.md).**

## Install (once, in the Genesis Python environment)
```bash
python3 -m pip install -r nmr_estimators/v44/requirements.txt
python3 -m pip install -r nmr_estimators/requirements-ai.txt
```
The AI needs PyTorch (installed with it) and Matplotlib for the live plot.

## Run (after Genesis is started as usual)
```bash
bash nmr_estimators/start_nmr_estimators.sh
```
Options: `--v44-only`, `--ai-only`, `--no-plot`, `--genesis-port N`. Two live windows open: V4.4, and the
UNH AI overlaid with V4.4 and `P_fit` (lower panel: differences). Ctrl-C stops the estimators; Genesis keeps running.

Run Genesis in its ssRF mode while burning: the sweeps are then tagged and the AI uses its hole-burnt network.

## Tests (offline, no hardware)
```bash
cd nmr_estimators/v44 && python3 -m pytest -q tests
```

## Scope and limits
- The AI and V4.4 agree within about 0.2–0.5 pp at equilibrium on the UNH 2025-12 cool-down. Agreement is not
  accuracy: accuracy numbers come from simulation with known P (see the AI repository's `docs/VALIDATION.md`). The full write-up is the single analysis note `UNH_NMR_polarization_analysis_note.pdf` (V4.4 + AI), distributed separately because it contains real UNH data.
- Without a TE measurement the absolute scale is known to about 1–2 % of P.
- The configuration is for the UNH 2025-12 d-butanol setup (31.5–31.9 MHz, 451 points).

Source repositories and versions: see `SOURCES.md`.
