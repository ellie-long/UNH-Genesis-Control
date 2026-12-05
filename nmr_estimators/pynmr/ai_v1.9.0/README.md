# AI v1.9.0 (frozen 2026-12-04)

Calibration-aware polarization networks for UNH d-butanol Q-meter sweeps. Trained on simulation only (known simulated P);
real data were used only to set up the simulator and for post-freeze checks.

| Output | Phase | Operating |
|---|---|---|
| Primary `P_pct` (robust prior: cal-Q mismatch + drift in training) | `aical2_Phase_v3.pt` | mean of `aical2_Operating_v3.pt`, `aical2_Operating_eq3.pt` |
| Cross-check `P_ideal_pct` (ideal-calibration prior, wing-gain normalised) | `aical2_Phase_ideal2.pt` | none |

Inputs: test sweep and mean of 20 equilibrium calibration sweeps (both projected off the readout span), plus 9 readout-span scalars.
Before the calibration block is accepted (20 sweeps, v1.7.0 P spread < 1 pp), and for hole-burnt sweeps, the listener reports v1.7.0.

Files: `ai18.py` (model + inference), `aical2_online.py` (Genesis listener, read-only), `manifest.json` (SHA-256),
`test_parity.py` -> `validation_round3.json` (known-P replicas of round 2/3, 48 runs x 15 sweeps per scenario).

Not yet done: 600-replica class budget, P = 5 % / low-|P| benchmark for this release, own hole-burnt model. No TE: real-data accuracy not established.

## v1.9.0 change
Phase primary is now the mean of `aical2_Phase_mixC.pt` and `aical2_Phase_mixD.pt` (gn=1), fine-tuned from `aical2_Phase_ideal2.pt`
on simulated robust-calibration (cal5), drift (cal4) and, for mixD, calibration-Q-mismatch (cal3) samples. One Phase model beats V4.5.0 in all
four combined known-P scenarios (perfect 0.151 vs 0.175, cal Q 0-3% 0.450 vs 0.482, 0-5% 0.765 vs 0.829, 20% drift 0.575 vs 1.993 pp).
Operating primary is now the mean of `aical2_Operating_mixA.pt` and `aical2_Operating_mixB.pt` (fine-tuned from eq3 on cal3+cal4 and cal4):
nominal 0.217 vs 0.363 pp (v1.8.0), 20% drift 0.382 vs 0.441, cal Q 0-3% 0.392 vs 0.241 (regression), all single classes improved. Phase cross-check unchanged. See `validation_round3.json`.
