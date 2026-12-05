# Validation of the UNH AI polarization estimator (v1.3.0; v1.5.0 and v1.6.0 additions in Step 9)

All accuracy numbers are from simulation with known truth P. The real-data numbers (Step 7) are descriptive only, because real data have no truth key. Step 3 describes the companion tutorial TE estimator, which is not in this package; Step 5 is the blind estimator (`unh_pol_estimator.blind`).

Simulation only. Estimators frozen before any real-data use. No real data, P_fit or V4.4 output used as a label. Values in percentage points (pp) of P.

## 0. Class taxonomy
| Type | Classes | What controls it |
|---|---|---|
| **Data-driven** | sweep noise (white + structured), reference noise (shared across sweeps) | averaging, acquisition |
| **Model-driven** | finite training / architecture / seeds ("regression part"); Q(P) assumption; lineshape and material model | training design, physics model |
| **Degeneracy** | directions the spectrum cannot identify: setup parameters vs P, scale (eta_L, gain) vs Q when Q is free | domain restriction, extra information (TE, setup log) |
| **Alignment (covariate / covariate drift)** | MC-to-data residual; TE calibration; reference P; gain drift; field shift; cable; setup drift | matching quality, hardware stability |
| **Abnormal** | bursts, phase jumps | flag and reject |
| **Hole burning** | ssRF sweeps: hole and mirrored bump in the lineshape | separate hole-burnt network, selected by the ssRF tag |

## Step 1 — Data-driven floor (Fisher / CRB, one sweep)
| Data available | P = 5 % | P = 30 % |
|---|---|---|
| TE + reference, setup known | 0.033–0.100 | 0.033–0.098 |
| TE + reference, 19 setup parameters free in tutorial coverage | +2–12 % on the above (degeneracy) | same |
| Blind: no TE, no reference, scale free | 1.7–2.7 | 0.3–0.9 |
| Blind: scale held to tutorial range | 0.16–0.25 | 0.27–0.64 |
This is what no estimator can beat with the given input.

## Step 2 — Alignment quality before training (MC vs real UNH, clean equilibrium blocks, 19 Operating / 3 Phase)
| | Operating | Phase |
|---|---|---|
| mean residual / signal peak | 0.31 % | 0.47 % |
| mean residual / one-sweep noise | ~8.5 sigma | ~4 sigma |
| part of residual varying with P | 83 % (shape/scale error at the 4 singularities) | similar |
| P bias it causes (injection into simulation, frozen AI) | -0.04…+0.01 | -0.46…-0.56 |
| same for V4.4 | -0.10…+0.03 | -0.53…+0.01 |
No physically justified freedom tested (multisite EFG distribution, circuit, readout) removed it; no unjustified terms were added.

## Step 3 — Tutorial TE/reference estimator (16-sweep, |P| ≈ 5 %)
| Class | Size | Type |
|---|---|---|
| noise | 0.008–0.025 (bound) | data |
| degeneracy | +2–12 % on bound | degeneracy |
| model / regression | 0.003–0.014 clean; 0.035 with noise | model |
| lineshape / second site / material | 0.031–0.047 / 0.040 | model |
| TE calibration (tolerance ~0.5 %) | 0.038 at 0.2 %, 0.066 at 1 % | alignment |
| reference P (tolerance ~0.03 %) | 0.066 at 0.05 % | alignment |
| gain ref vs sweep (tolerance < 1e-6) | 0.058 at 1e-6 | alignment (covariate) |
| field shift (recentred, TE at field) | 0.033–0.047 | alignment |
| cable (±5 cm) | 0.028–0.063 | alignment (covariate) |
| phase jumps / bursts | 0.045 / 0.122 | abnormal |
| **all in tolerance, jointly** | **0.052 (1.03 %), bias 0.000** | |
| cross terms | -0.024 near 5 %, +0.023 full range | classes do not add in quadrature |

## Step 4 — UNH estimator without TE (frozen AI, Q free vs V4.4), 600 joint replicas, full P range: bias / sd
| Estimator, mode | noise | setup | eta_L | gain | covariate | Q viol. | **all** |
|---|---|---|---|---|---|---|---|
| AI, Operating | -0.06 / 0.13 | -0.03 / 0.86 | -0.05 / 0.44 | -0.08 / 0.44 | -0.04 / 0.11 | -0.06 / 0.10 | -0.01 / 0.95 |
| V4.4, Operating | -0.00 / 0.04 | -0.02 / 0.74 | +0.02 / 0.36 | +0.00 / 0.00 | +0.01 / 0.01 | -0.03 / 1.32 | -0.05 / 1.40 |
| AI, Phase | +0.02 / 0.13 | +0.01 / 0.67 | +0.00 / 0.44 | -0.01 / 0.43 | -0.22 / 0.16 | +0.12 / 0.36 | -0.16 / 0.89 |
| V4.4, Phase | +0.00 / 0.05 | +0.20 / 5.92 | +0.01 / 0.36 | -0.00 / 0.00 | +0.00 / 0.01 | +1.14 / 8.31 | +1.18 / 10.29 |
Band-resolved RMS (|P| ≈ 5 % and 40–50 %) is in Step 8 of the main report. Class correlations: fig_class_corr.png.
Sum of class mean squares vs joint: AI Op 1.18 vs 0.90, Ph 1.07 vs 0.81 pp^2 (negative cross terms); V4.4 Op 2.44 vs 1.95.
**Key degeneracy finding:** with Q tied to P (r3 network) the lineshape fixes the scale, and setup / eta_L / gain fall to 0.09 / 0.05 / 0.05 pp,
but Q violation then costs 3.45 (Op) / 11.9 (Ph) pp. With Q free (frozen AI) Q violation drops to 0.10 / 0.36 but scale becomes degenerate with Q
(setup 0.86, eta_L 0.44, gain 0.44). The choice moves error between a model class and a degeneracy class; only TE or an independent Q measure removes it.
Correlations: noise–covariate 0.76 and covariate–Q 0.74 (Op AI): drift and Q violation are partly the same spectral direction; setup–eta 0.5–0.6.

## Step 5 — Blind estimator (no TE, no reference), per sweep
| Class | Size | Type |
|---|---|---|
| noise + model at true setup | 0.18–0.26 at ±5 %, 0.65–0.95 at 30 % | data + model (at the Fisher bound 0.16–0.25 near 5 %) |
| within-run drift ±2 kHz | no change | alignment, covered |
| reference P (self-reference = first 16 sweeps) | 1:1 common shift per run | alignment, irreducible without TE |
| signal scale (which tutorial fit) | factor 0.6–1.4 per run | degeneracy, dominant, irreducible without TE |
| abnormal sweeps | 2–113 flagged per run | abnormal |

## Step A — Bounds of variation in the training data and their physics motivation (UNH simulator)
Centre = calibrated UNH circuit (L0 30 nH, C_stray 0 pF, eta_L 0.0986, cable 3.866 m, U, phi0, V_DC as calibrated). Training uses the normal level; extended is validation only.
| Parameter | Normal | Extended | Physics motivation | Correlation |
|---|---|---|---|---|
| tune capacitance C_knob | ±2 % | ±5 % | knob reset accuracy; extended after retuning cable and coil | retuned: C chosen so Im Z_in(f_ref) is preserved, which ties it to cable, L0, C_stray, eta_L |
| cable length | ±1 % | ±5 % | lambda/2 cut tolerance, velocity factor and temperature; extended = re-cut/replaced cable | enters retune |
| coil inductance L0 | ±2 % | ±10 % | coil geometry, thermal contraction at 1 K; extended = different coil build | enters retune |
| stray capacitance C_stray | 0…+0.5 pF | 0…+3 pF | lead dress and cryostat wiring; calibrated value is at the physical bound 0, so one-sided | enters retune |
| drive voltage U | ±1 % (0.495–0.505 V) | ±5 % | RF source amplitude stability | independent |
| filling factor eta_L | ±2 % | ±10 % | bead packing fraction and target loading | enters retune; sets signal scale |
| reference phase phi0 | ±2° | ±10° | phase-sensitive detector reference setting | independent (open: re-phase after retune?) |
| detector offset V_DC | ±1 mV | ±10 mV | DC offset drift of the detector | independent |
| phase slope / curvature | Gaussian, calibration prior | — | cable dispersion from calibration fit | independent |
| lineshape centre shift | ±0.002 | — | magnet field setting / drift | independent |
| polarization P | uniform −70…+80 % | — | full physical DNP range, both signs | label |
| tensor Q | 50 % Q(P); 50 % Q(P)·U(0.95, 2.0), clipped to 3|P|−2 ≤ Q ≤ 1 | — | spin-temperature value; free part covers real free-Q fits (ratio p5–p95 Op 1.00–1.20, Ph 0.98–1.92) | — |
| material lineshape (matching only) | split 0.055–0.075 MHz, eta 0–0.25, OD fraction 0.08–0.12, OD split ratio 1.15–1.45, Gaussian ≤ 0.02 MHz | — | two-site d-butanol (CD3 / OD) multisite theory | — |
| noise | white + structured, 0.5–4x measured baseline noise | — | measured baseline noise, varied above and below | independent |
Abnormal domain (validation only): bursts (10 % of sweeps), phase jumps.
Hole-burnt network training (simulation only, 80,000 per mode): 70 % hole-burnt, 30 % equilibrium; 0–3 Lorentzian holes per branch, mirrored bump 0.5, width 0.003–0.04 MHz, saturation 0–1; dispersion from the Hilbert transform; label = post-burn area P.
Lineshape figures per level: fig_gallery_Operating.png / fig_gallery_Phase.png (UNH), fig_tutorial_gallery.png (tutorial).

## Step B — Quantitative data matching (MC vs real UNH, before training)
Clean regions = equilibrium sweeps, good-sweep filter, blocks of 50 sweeps in time order (19 Operating, 3 Phase blocks, several hours).
Residual in units of the one-sweep noise sigma_1 (one block's white level = 0.141):
| | Operating | Phase |
|---|---|---|
| mean residual RMS over bins (offset/accuracy) | 8.5 sigma_1 (inline 9.3, wings 6.1) | 4.2 sigma_1 (inline 4.8, wings 2.6) |
| block-to-block spread RMS (precision over runs/times) | 3.6 sigma_1, 83 % of it explained by P (a shape/scale term) | 0.41 sigma_1 (stable) |
| per-block chi2/dof (inline / wings) | 3,700–6,200 / 1,000–2,500 | 1,120–1,180 / 320–350 |
| mean residual relative to the signal peak | 0.31 % | 0.47 % |
| consequence for P (injected into simulation, frozen AI) | −0.04…+0.01 pp | −0.46…−0.56 pp |
The match is sub-percent of the signal but far from noise-level: chi2/dof ≫ 1. In P it is negligible for Operating and a −0.5 pp bias for Phase.

## Step C — Regression to reduce error in the worst places, with propagated covariance
Covariance per sweep built from the class decomposition (frozen AI, Operating): sweep-random sd (noise; locally measured where larger),
covariate drift (0.11 pp, AR correlation time 0.5 h) and a common scale term (2.8 % of P: setup + eta_L + gain at 45 %), fully correlated in a run.
The trend (two-component buildup) is fit by GLS with this matrix; bands come from 200–300 replicas sampled from the matrix and refit.

Simulation with known P (worst region 1–2 h has 4x noise), RMS vs truth over 300 replicas (pp):
| Region | raw, random part | trend, random part | raw, total | trend, total |
|---|---|---|---|---|
| 0–0.5 h | 0.13 | 0.025 | 0.52 | 0.50 |
| 0.5–1 h | 0.13 | 0.017 | 0.85 | 0.84 |
| **1–2 h (worst)** | **0.52** | **0.018** | 1.12 | 0.99 |
| 2–4 h | 0.13 | 0.009 | 1.13 | 1.12 |
| 4–6 h | 0.13 | 0.010 | 1.20 | 1.19 |
The trend removes the random part everywhere, most in the worst region (29x there). The common scale class passes through unchanged.

UNH Operating equilibrium (974 sweeps, step at 3.6 h), median band per region (pp):
| Region | before random | after random | before total | after total |
|---|---|---|---|---|
| **0–0.5 h (fast buildup, worst)** | **1.44** | **0.16** | 1.55 | 0.55 |
| 0.5–1 h | 0.58 | 0.06 | 1.25 | 1.10 |
| 1–2 h | 0.18 | 0.016 | 1.25 | 1.24 |
| 2–3.6 h | 0.13 | 0.009 | 1.28 | 1.28 |
| > 3.6 h | 0.13 | 0.011 | 1.34 | 1.34 |
Asymptote parameter 45.56 % ± 0.014 (random) ± 1.34 (total); end-of-run value including the post-3.6 h component 47.64 %.
Correction: the earlier "final 45.55 %" was the asymptote parameter of the first component, not the end-of-run polarization.

## Step 6 — What we control vs what we are stuck with
| Controllable (model / method) | Stuck without new information |
|---|---|
| model / regression floor (0.003–0.04 pp clean) | scale: eta_L, gain, blind signal scale (needs TE) |
| noise efficiency (AI 0.13–0.15 vs V4.4 0.04–0.06 per sweep) | reference P, TE calibration accuracy |
| choice of Q model (moves error model <-> degeneracy) | MC-data residual: Phase -0.5 pp bias until the lineshape mismatch is understood |
| abnormal-sweep flagging; hole-burnt network | real hole shape vs the simulated hole model (not yet measured) |

## Step 7 — Real data (after freeze; descriptive, no truth key)
UNH Operating plateau 45.55 ± 0.02 (stat after regression) ± 1.11 (extraction, joint) %. Phase equilibrium offset vs V4.4 -0.53 pp = predicted alignment bias.
UVA blind: shape follows earlier CSVs (corr 0.994); magnitude limited by the scale class.
Regression reduces only the sweep-random part; common-mode classes pass through unchanged.

## Step 8 — Hole-burnt (ssRF) sweeps
Independent hole-burnt simulation with known post-burn P (1,500 per mode, seeds separate from training):

| RMS [pp] | Operating | Phase |
|---|---|---|
| hole-burnt network (noiseless) | 0.84 (0.83) | 0.70 (0.70) |
| equilibrium network | 3.54 | 3.80 |
| V4.4 equilibrium fixed-Q fit (300 sweeps) | 14.1 | 15.4 |
| Genesis hole-burn area method, P > 0 (43 / 35 sweeps; returns 0 for P < 0) | 7.8 | 9.2 |
| hole-burnt network on varied hole models | 0.83–0.92 | 0.69–0.77 |

Classes for hole-burnt sweeps (`class_sigma_holeburnt.json`): the equilibrium classes re-measured with the hole-burnt network, plus `holeburn` (noiseless burnt-sweep residual); `all` = max(joint classes, burnt-sweep RMS) combined with gain and covariate, a conservative upper value.

A single network trained on equilibrium + hole-burnt spectra (160,000 per mode, 3 seeds) was not adopted: better on burns, setup and scale, but worse in Operating alignment (0.48–0.59 vs 0.11 pp) and Q-violation (0.58–0.64 vs 0.12 pp), and 4x more scatter against V4.4 on real Operating equilibrium.

A second attempt added random smooth simulated distortions during training (Legendre degree ≤ 8 plus 1–3 Gaussian bumps, RMS drawn uniformly up to 1× the measured alignment-residual RMS, plus a stronger setting; the measured pattern itself is not used). It was also not adopted: Operating alignment 0.55–0.63 vs 0.11 pp, Q-violation 0.63 vs 0.12 pp, all-class 1.14–1.16 vs 0.95 pp, and real Operating equilibrium AI − V4.4 of −0.94 to −1.19 ± 0.6 pp vs −0.14 ± 0.15 pp. It improved setup variation (0.31–0.33 vs 0.85 pp) and Phase all-class (0.85–0.86 vs 0.90 pp).

**v1.4.0 hole-burnt estimator.** Descriptive fits of the simulator hole model to 28 real Phase burn sweeps (residuals after readout projection, in single-sweep-noise units) found the early and late burn described (1.3–1.6) but the strongest burn (sweeps 1885–2025) not (5.3; holes at the 0.1 MHz width limit, mirror bump 0.84–1.05 instead of 0.5). The real fits were used only to choose wider simulation ranges, never as labels: 1–4 holes, width 0.003–0.12 MHz, mirror bump uniform 0.3–1.1 per sweep, 25 % Gaussian holes; 80,000 sweeps per mode; three seeds, averaged. RMS [pp], Operating / Phase, v1.4.0 (v1.3.0): original test 0.85 / 0.71 (0.84 / 0.70); new independent widened test 0.83 / 0.69 (0.93 / 0.93); wide 0.77 / 0.65 (0.83 / 0.73); bump 0.3 / 0.7, Gaussian, up to 4 holes 0.87–0.90 / 0.69–0.73 (0.87–0.92 / 0.69–0.77). Noiseless burnt-sweep residual (`holeburn` class) over all seven sets is lower than v1.3.0 in every |P| band. Near |P| = 5 % on equilibrium sweeps (nominal setup) it is 0.17 / 0.19 pp vs 0.14 / 0.13 pp for the equilibrium network, as for v1.3.0. On the real burn v1.4.0 − v1.3.0 is −0.11 ± 0.24, −0.08 ± 0.17, −0.01 ± 0.12 pp (early, strong, late). `alignment_bias_pp` for hole-burnt sweeps is unchanged from v1.3.0 (not re-measured).

Real ssRF block (UNH Phase, sweeps 1744–2171, after freeze, gain removed, 426 of 428 accepted): mean P over the burn 43.3 % (hole-burnt network), 44.4 % (equilibrium network), 44.3 % (V4.4), 42.7 % (Genesis P_fit). Descriptive only.

**Noise-gap experiment (not adopted).** The equilibrium network's per-sweep noise with the setup known is 0.07 / 0.05 pp (Operating / Phase) against 0.01–0.02 pp for a V4.4 fit told the setup. Fine-tuning the frozen network with four noise copies per simulated spectrum and a penalty on the spread of their predictions (weights 1 and 4) did not reduce it: 0.074 / 0.061 and 0.087 / 0.108 pp; the noise class rose from 0.15 / 0.13 to 0.24–0.48 pp and the all-class error was 1.00 / 0.89 and 0.96 / 1.07 pp (frozen 0.95 / 0.90). The earlier larger-data 3-seed ensemble (r8) also raised it (0.15 / 0.12 pp). Noise is below 1 % of the all-class variance, so the frozen equilibrium network is kept.

## Step 9 — v1.6.0: step-by-step error, mitigation map, low-|P| benchmark (simulation, known P)

**Change in v1.6.0.** Operating equilibrium P gets a smooth bias curve: a Chebyshev degree-9 least-squares fit of P_true − P_AI vs P_AI on 24,000 independent training-domain simulations (N-level setup, eta_L, gain ±2 %, 50 % Q-violated with Q/Q(P) in 0.95–1.25, train-split noise), tabulated on a 1 pp grid in [−60, 70] % and zero at −70 / +80 %. `P_equilibrium_raw_pct` keeps the uncorrected value; the Q-violation flag uses it, so flags are unchanged. Phase and the hole-burnt networks are unchanged from v1.5.0.

**Cumulative steps (1,500 sims per mode, same truth carried through; RMS all P / |P| < 10 %, pp).** v1.6.0 Operating vs v1.5.0:

| Step | class | v1.5.0 Op | v1.6.0 Op | Phase (both) |
|---|---|---|---|---|
| clean, nominal | model | 0.126 / 0.058 | 0.050 / 0.035 | 0.076 / 0.015 |
| + measured noise | data | 0.151 / 0.103 | 0.094 / 0.091 | 0.115 / 0.078 |
| + circuit setup | degeneracy | 0.738 / 0.152 | 0.726 / 0.143 | 0.394 / 0.112 |
| + eta_L | degeneracy (scale) | 0.848 / 0.164 | 0.834 / 0.156 | 0.504 / 0.133 |
| + gain | degeneracy (scale) | 0.940 / 0.185 | 0.927 / 0.179 | 0.593 / 0.150 |
| + sim–data residual | alignment | 0.939 / 0.189 | 0.927 / 0.183 | 0.617 / 0.284 |
| + Q violation | model assumption | 0.940 / 0.188 | 0.935 / 0.182 | 0.834 / 0.285 |

**Low-|P| benchmark (nominal setup, measured noise 1×, hardware scale excluded; 400 trials).** Phase, one sweep: 0.047 / 0.047 pp at P = +5 / −5 % (bias +0.012 / −0.024) — meets < 0.05 pp. Operating v1.6.0: one sweep 0.087 / 0.063 pp, mean of 3 sweeps 0.056 / 0.041 pp (bias −0.035 / +0.023) — not yet met at +5 %. With the full normal-domain setup spread the |P| < 10 % error is 0.18 pp (Operating) and 0.15–0.29 pp (Phase), dominated by the setup and scale (degeneracy) classes.

**Mitigation map (frozen v1.5.0 networks; 200 replicas per condition).** Raw AI error is 0.3–4 pp for second-site fraction 0.04–0.20, main splitting ±5 %, linewidth ×1.5, asymmetry 0.10 and cable ±2–5 %, and 2–10 pp for field shifts of 5–10 kHz (training covers ±2 kHz). A linear recalibration fitted on independent replicas of the same characterised condition returns all cases except a ≥10 kHz shift to 0.08–0.34 pp. A material/field-aware network trained on 120k extra simulations (second-site fraction 0.02–0.22, splitting ±5 %, width ×0.75–1.5, eta 0–0.10, field ±10 kHz) holds 0.20–0.30 pp across all these conditions, but costs noise precision (0.26 vs 0.15 pp) and Q-violation robustness (1.23 vs 0.94 pp Operating); it is not adopted and is the documented fallback for characterised field/material shifts.

**Small P.** The absolute error is smooth through P = 0 (Operating 0.07, Phase 0.04 pp per sweep at measured noise); the sign is never lost.

**Real UNH (descriptive).** On the 32-sweep Operating real subset v1.6.0 shifts P by +0.05 pp on average (−0.02 to +0.27 pp); flags are unchanged.

## Open items (what limits this version)
1. **Scale degeneracy without TE:** with Q free, signal scale (eta_L, gain) cannot be separated from Q. Use a TE or a known-P reference with `apply_scale_calibration` to remove it (see README).
2. **Near |P| = 5 %:** at nominal setup Phase meets 0.05 pp in one sweep; Operating reaches 0.04–0.06 pp with 3 sweeps (bias up to 0.035 pp). With the full setup spread the joint error is 0.18 pp (Operating) and 0.15–0.29 pp (Phase); removing it needs measured setup values and a TE/known-P point.
3. **phi0:** it is sampled independently of the retune. Tying it to the retune would narrow the setup class.
4. **C_stray:** it is covered from 0 to +3 pF. The extended range to +5 pF is not yet trained.
5. **Hole-burnt (ssRF) sweeps:** handled by the hole-burnt network, selected only by the Genesis ssRF tag. Since v1.4.0 it is trained on widened holes; the strongest real burn is still only described to about 5x noise by the simulator, and that estimator reads 0.4–0.6 pp below the equilibrium network on real equilibrium sweeps.
6. **Phase MC-to-data mismatch:** it is measured at -0.5 pp. It is reported in `alignment_bias_pp` and is not subtracted.

## Step 10 — v1.7.0: low-|P| network (simulation, known P)

A 2-seed network trained only on simulated |P| < 15 % is blended into the v1.6.0 output: weight 1 below |P| = 8 %, linear to 0 at 12 %, so above 12 % v1.7.0 equals v1.6.0. Hole-burnt routing and Q-violation flagging are unchanged.

| Simulated, pp | v1.6.0 | v1.7.0 | V4.4 |
|---|---|---|---|
| Operating +5 %, 1 / 3 sweeps | 0.086 / 0.059 | 0.050 / 0.029 | — |
| Operating all-source, \|P\| < 10 % | 0.177 | 0.163 | 0.150 |
| Phase all-source, \|P\| < 10 % | 0.284 | 0.171 | 1.778 |
| All-source, full range, Operating / Phase | 0.943 / 0.853 | 0.943 / 0.848 | 1.478 / 10.705 |

V4.4 is run on the same 600 replicas per mode. A second seed reproduces the result; the 8–12 % handover has no step; the 0.5–4× white / 0–2× structured noise scan shows no regression beyond +0.004 pp. On all 1868 equilibrium-tagged real UNH sweeps (2025-12-15/16), v1.7.0 differs from v1.6.0 only where |P| < 12 %: +0.013 ± 0.056 pp (max 0.25) for |P| < 5 % (712 sweeps), +0.026 ± 0.082 pp (max 0.34) for 5–12 % (36 sweeps), exactly 0 above 12 %, no Q-violation flag changes. Without TE this is the size of the change, not an accuracy.
