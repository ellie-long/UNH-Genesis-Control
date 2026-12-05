# Sources of the companion estimators

| Estimator | Source of truth | Version here |
|---|---|---|
| V4.4 (physics fit), `v44/` | churamani2030dev/genesis_integrate (private), commit 44ae762 | vendored copy: `v43_online/`, `config/`, `tools/live_plot.py`, `tests/` (fork copy differs only in: live_plot.py lower-panel label says V4.4 and its y-axis scales to the data; test_calibrate.py skips the test that needs recorded UNH data) |
| UNH AI (simulation-trained networks) | churamani2030dev/genesis_mission_phase_I (private until release), tag v1.7.0 (commit 3890482); vendored in `nmr_estimators/ai_pkg` | installed from `nmr_estimators/ai_pkg` (`requirements-ai.txt`) |
| AI v1.9.0 (calibration-aware networks on top of v1.7.0), `pynmr/ai_v1.9.0/` | frozen 2026-12-04, simulation-only training | vendored copy with `manifest.json` (SHA-256); uses `unh_pol_estimator` 1.7.0 from `ai_pkg` |
| V4.5.1 (physics fit), `pynmr/v4.5.1/` | V4.5.0 (frozen 2026-12-04, subclass of V4.4) plus one change: Phase calibration only from sweeps with \|P\| ≥ 5 % | vendored copy with `manifest.json` (SHA-256); tests 19 passed / 1 skipped (real-data fixture is private) |

Change the estimators in their source repositories, then update the copy or tag here.
No real UNH sweep data or per-sweep results are included.

Release check (V4.4 + UNH AI v1.7.0, on this branch): AI package tests 24 passed / 1 skipped (real-data fixture is private);
known-P simulation demo (`tools/truth_demo.py`) runs; headless Genesis replay in equilibrium mode (120 sweeps) and ssRF mode
(80 sweeps, AI routed to its hole-burnt network) gives one V4.4 and one AI result per Genesis fit.
No TE measurement exists, so agreement on real sweeps is consistency, not absolute accuracy.
