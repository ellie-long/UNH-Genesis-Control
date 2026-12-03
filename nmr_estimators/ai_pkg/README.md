# unh_pol_estimator — simulation-trained deuteron vector polarization (UNH d-butanol), frozen v1.7.0

Per Q-meter sweep it gives signed vector polarization **P [%]**, an error split by class, the measured
MC-data alignment bias, and domain flags. It also has an optional per-run trend regression.
It is independent of V4.4 and does not modify V4.4.

## Provenance (what it is and is not)
- Networks: `dnn_extra` (4 hidden dense layers). The primary model leaves Q free (r4Q). A second model has Q tied to P through the
  spin-temperature relation (r3) and is used **only** for the Q-violation flag.
- Training data: **simulation only** (V4.4 circuit + d-butanol lineshape simulator, UNH calibrated circuit,
  the normal setup domain, retuned tune capacitance, real-baseline noise library). No real-data predictions,
  `P_fit` or V4.4 output was ever used as a label.
- Input grid: the UNH grid, 451 bins, 31.5–31.9 MHz, which is the same grid the training spectra were simulated on.
  Other grids are rejected and are never resampled.
- Input transform: the per-sweep readout span {Re u0, Im u0, 1} is projected out, matching V4.4's per-sweep linear solve.
  No TE, reference or baseline sweep is needed.
- `data/MANIFEST.json` holds SHA-256 hashes of every frozen file. A changed file makes loading fail.

## Install / run
```bash
pip install .            # numpy, scipy, torch, pandas
python -m pytest -q tests
python -m unh_pol_estimator sweeps.npz out.csv [--regress]
```
The `sweeps.npz` keys are `X` (n,451) [V] and `mode` (n,) set to `Operating`|`Phase`. Optional keys are `f` (451,) MHz, `tag` (n,),
`t` (n,) s and `run` (n,).

```python
from unh_pol_estimator import UNHPolarizationEstimator, quality_score, regress_run
est = UNHPolarizationEstimator()                 # verifies hashes
r = est.predict(X, "Operating", freq_mhz=f, tags=tags)
r["P_pct"], r["sigma_all_pp"], r["in_domain"], r["flag_Q_violation"]
reg = regress_run(t, r["P_pct"], quality_score(X), r["sigma_noise_pp"])   # one run, in-domain sweeps
```

## Outputs per sweep
| field | meaning |
|---|---|
| `P_pct` | signed vector polarization [%]: equilibrium network (Q free), or the hole-burnt network on `ssRF`-tagged sweeps |
| `model_used` | `equilibrium` or `holeburnt` (selected by the `ssRF` tag) |
| `P_equilibrium_pct`, `P_holeburnt_pct` | both networks' P for every sweep, for comparison |
| `sigma_holeburn_pp` | hole-burnt sweeps only: residual error of the hole-burnt estimator on noiseless simulated burns, all seven hole-model test sets (0 on equilibrium sweeps) |
| `sigma_noise_pp` | data-driven: one-sweep noise |
| `sigma_setup_pp` | degeneracy/alignment: circuit setup inside the normal domain |
| `sigma_eta_pp`, `sigma_gain_pp` | scale (alignment): filling factor ±2 %, gain |
| `sigma_covariate_pp` | alignment: covariate drift (MC-data residual pattern) |
| `sigma_qviol_pp` | model: tensor polarization off the spin-temperature curve |
| `sigma_all_pp` | all classes varied jointly (not a quadrature sum; classes are correlated) |
| `alignment_bias_pp` | measured MC-data residual propagated to P (Operating −0.02, Phase −0.53); reported, **not subtracted** |
| `flag_out_of_range` | P outside [−80, 100] % |
| `flag_Q_violation` | \|primary − Q-tied\| above the 99th percentile seen on simulation, so Q is likely off its equilibrium value |
| `flag_hole_burnt_tag` | tag contains `ssRF`: the hole-burnt network is used |
| `in_domain` | not out of range |

The class sigmas come from joint simulation replicas, binned in |P| (0–5–15–30–45–60–100 %):

| \|P\| | 0–5 | 5–15 | 15–30 | 30–45 | 45–60 |
|---|---|---|---|---|---|
| Operating, all classes [pp] | 0.12 | 0.31 | 0.62 | 1.04 | 1.24 |
| Phase, all classes [pp] | 0.31 | 0.36 | 0.51 | 0.85 | 1.22 |

## Live use beside Genesis (read-only)
```bash
python -m unh_pol_estimator.listener --csv results_ai.csv     # reads 127.0.0.1:8778, publishes results on 127.0.0.1:8791
```
`AIOnline.process(record)` takes one Genesis fit record (`raw`, `freqs_mhz`, `fit_type`) and returns one result dict. It handles these stream conventions:
- **Frequency axis:** accepts both `centre + span*(i/n - 0.5)` and 31.5..31.9 MHz inclusive. Anything else gives `GRID_MISMATCH` and no P.
- **Readout mode:** detected from |mean|/std, since Phase is ≥ 20 and Operating ≤ 2. In-between sweeps are refused with `READOUT_MODE_AMBIGUOUS`.
- **Gain:** the replay's Phase gain (×17.05) is detected from the readout level and removed (`VME_GAIN_REMOVED`). Any other gain gives `GAIN_MISMATCH` and no P.
- **Fit types:** `baseline`/`no_nmr` records are skipped, and `ssRF` records use the hole-burnt network.

- **Hole-burnt sweeps:** Genesis `fit_type`/`mode` `ssRF`, `hole-burnt` or `freq-hopping` → hole-burnt network (`model_used = holeburnt`, warning `HOLE_BURNT_MODEL`). Run Genesis in its ssRF mode while burning, otherwise those sweeps are labelled `equilibrium` and cannot be told apart.

### Integration recipe (UNH Genesis online fitter, unchanged)
```bash
# terminal 1: Genesis as usual (publishes fit records on 127.0.0.1:8778)
cd UNH-Genesis-Control && python -m online_fitter.run --material d-butanol
# terminal 2: this estimator beside it
cd genesis_mission_phase_I && source .venv/bin/activate && python -m unh_pol_estimator.listener --csv results_ai.csv
```
One-command replay test (activate this package's venv first):
```bash
bash tools/replay_test.sh ../UNH-Genesis-Control /path/to/data_record_2025-12-15-16.csv ../genesis_integrate/.venv/bin/python
```
Replay check (Genesis `mock_labview_client`, full 2025-12 cool-down, 2,337 sweeps): every sweep received; 2,329 P values identical to the offline frozen run (|ΔP| < 1e-3 pp), 8 refused with a warning.

The listener sends nothing back to Genesis. It is separate from, and independent of, V4.4.

### Live plot of predicted P (two windows, or overlay)
```bash
# window 1: UNH AI, overlaid with V4.4 (when its listener runs) and Genesis P_fit; lower panel = differences
python -m unh_pol_estimator.live_plot
python -m unh_pol_estimator.live_plot --ai-only      # UNH AI and P_fit only
# window 2 (optional): V4.4's own live plot, from the separate genesis_integrate repo (unchanged)
cd genesis_integrate && .venv/bin/python tools/live_plot.py
```
The plot reads the listeners' loopback streams (UNH AI 8791, V4.4 8790); it does not touch Genesis or V4.4.
On real data the overlay shows agreement, not which estimator is right (true P is unknown); accuracy comes from the
simulation tests in `docs/VALIDATION.md`. On macOS with Homebrew Python, a window needs `brew install python-tk`;
without a GUI the plot is written to `live_plot.png` at each refresh.

## UVA blind data (tutorial physics): second estimator
Use this for the UVA blind file: raw sweeps on the 500-point tutorial grid, with no TE and no reference. It is a separate frozen model, trained only on tutorial simulation. The UNH estimator refuses these sweeps, and this one refuses UNH sweeps.
```bash
python -m unh_pol_estimator.blind butanol-multisite-20runs-blind.npz blind_P.csv     # 1000 sweeps per run
```
```python
from unh_pol_estimator import BlindPolarizationEstimator
o = BlindPolarizationEstimator().predict_run(X_run)   # one run, in time order
o["P_pct"], o["P_hyp_spread_pp"], o["posterior"]
```
How it works, for each run:
1. The reference is a self-reference: the trimmed mean of the first 16 sweeps.
2. A classifier picks the fit hypothesis, pooled over the run.
3. Five per-fit networks each estimate P.
4. P is their posterior-weighted mean.

Simulation results (truth known):
- The classifier puts posterior 1.0 on the true fit.
- Per-sweep RMS error is 0.58–0.96 pp, depending on the fit.
- On the 20,000 blind sweeps, this package reproduces the frozen blind predictions to 5e-6 pp.

Limit: without TE the absolute scale of the blind file is known only to about 0.6–1.4×, and no model can remove that.

## Optional absolute-scale calibration (TE or known-P reference)
Without TE the absolute scale is the dominant error, roughly 1 pp at P ≈ 45 %. If a TE or another known-P reference exists in the same setup, run:
```python
from unh_pol_estimator import scale_from_reference, apply_scale_calibration
k, sk = scale_from_reference(P_ai_ref, P_ref, sigma_ref_pp, sigma_ai_pp)
rc = apply_scale_calibration(est.predict(X, "Operating"), k, sk)
```
This scales P by k and replaces the eta/gain classes with the calibration error.

Full validation (error budget by class and step, training bounds, data matching, regression, open items): `docs/VALIDATION.md`.
The single analysis note (V4.4 + AI, `UNH_NMR_polarization_analysis_note.pdf`) holds the full write-up; it contains real UNH data and is distributed separately, not in this repository.

## Regression (`--regress`, `regress_run`)
This follows the V4.3 `pool43` method:
1. A spectrum-quality gate rejects bad sweeps from the fit (z > 6 on `quality_score`). The decision uses the spectrum only, never P.
2. A model-free robust local-linear trend with leave-one-out bandwidth and bisquare weights is fitted. Noisy but valid sweeps are down-weighted, not removed.
3. Rejected sweeps are gap-filled from trusted neighbours.

Every sweep keeps `P_pct`, plus `P_regressed`, `trend_sd_pp` and `P_best`. The band `trend_sd_pp` is statistical only.
The common-mode classes (setup, η, gain, alignment) are not reduced by regression, so add `sigma_setup/eta/gain` and the bias separately.

## Validation (simulation with known P; real UNH has no truth key)
| test | Operating | Phase |
|---|---|---|
| random setups, normal domain, RMS [pp] | 0.85 | 0.66 |
| same, near \|P\| = 5 % | 0.15 | 0.13 |
| noise only, setup known (SD) | 0.07 | 0.05 |
| all classes jointly | 0.95 | 0.90 |
| V4.4 all classes jointly | 1.40 | 10.4 |

Hole-burnt sweeps (independent hole-burnt simulation, known post-burn P, 1,500 per mode; one or two holes, width 0.003–0.04 MHz, saturation 0–1).
Since v1.4.0 the hole-burnt estimator is the mean of three networks trained on widened holes (1–4 holes, width up to 0.12 MHz,
mirror bump 0.3–1.1, 25 % Gaussian), chosen after descriptive fits to the real UNH burn showed wider holes and a larger bump:

| RMS [pp] | Operating | Phase |
|---|---|---|
| hole-burnt estimator v1.4.0 (v1.3.0) | 0.85 (0.84) | 0.71 (0.70) |
| same, widened holes as above, independent set (400 per mode) | 0.83 (0.93) | 0.69 (0.93) |
| same, wide holes 0.04–0.08 MHz | 0.77 (0.83) | 0.65 (0.73) |
| equilibrium network on the same sweeps | 3.54 | 3.80 |
| V4.4 (equilibrium fixed-Q fit, 300 sweeps) | 14.1 | 15.4 |
| Genesis hole-burn area method, P > 0 only (43 / 35 sweeps) | 7.8 | 9.2 |
| hole-burnt estimator v1.4.0, other hole models (Gaussian, mirror bump 0.3/0.7, up to 4 holes) | 0.87–0.90 | 0.69–0.73 |

The hole-burnt network is used only on `ssRF`-tagged sweeps: on equilibrium sweeps it is less accurate than the equilibrium network near |P| = 5 % (0.30 vs 0.19 pp Operating, 0.57 vs 0.38 pp Phase).

Real-data checks (UNH 2025-12 cool-down) were done once, after freezing; the data and per-sweep results are kept private.

## Known limits
- Without TE or a measured filling factor, the scale class (η_L, gain) is irreducible at about 1–2 % of P.
- Near |P| = 5 %, the joint all-class error is 0.19 (Operating) and 0.38 (Phase) pp; the 1 %-relative target (0.05 pp) is not met without TE.
- Hole-burnt (ssRF) sweeps are only recognised by the Genesis `ssRF` tag. Descriptive fits to the real burn: early and late burn are described at the noise level, the strongest burn (sweeps 1885–2025) only to about 5x noise; there v1.4.0 and v1.3.0 differ by −0.1 pp on average. on the real ssRF block the hole-burnt network reads 0.4–0.6 pp below the equilibrium network also at equilibrium (alignment), reported in `alignment_bias_pp` (Operating −0.45, Phase −0.94 pp). Q-flagged sweeps should be used with caution.
- φ0 is sampled independently of the retune. C_stray is varied 0 to +3 pF (extended domain to +5 pF not yet covered).
