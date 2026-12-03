import os
import numpy as np
import pytest

from unh_pol_estimator import UNHPolarizationEstimator, verify_manifest, quality_score, quality_gate, regress_run, AIOnline
from unh_pol_estimator.online import VME_GAIN

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
SIM = np.load(os.path.join(FIX, "sim_randomN.npz"))
HB = np.load(os.path.join(FIX, "sim_holeburnt.npz"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def est():
    return UNHPolarizationEstimator()


def test_manifest_hashes():
    assert len(verify_manifest()["sha256"]) == 29


@pytest.mark.parametrize("mode", ["Operating", "Phase"])
def test_reproduces_frozen_outputs(est, mode):
    np.testing.assert_allclose(est.predict(SIM["Y_" + mode].astype(float), mode)["P_pct"], SIM["Pexp_" + mode], atol=1e-3)


@pytest.mark.skipif(not os.environ.get("UNH_REAL_FIXTURE"), reason="real UNH fixture is private (set UNH_REAL_FIXTURE)")
def test_reproduces_frozen_real_unh(est):
    Z = np.load(os.environ["UNH_REAL_FIXTURE"], allow_pickle=True)
    r = est.predict(Z["X"], Z["mode"], freq_mhz=Z["f"], tags=Z["tag"])
    np.testing.assert_allclose(r["P_equilibrium_pct"], Z["P_pct"], atol=1e-3)
    eq = ~r["flag_hole_burnt_tag"]
    assert (r["in_domain"][eq] == Z["in_domain"][eq]).all() and (r["flag_Q_violation"] == Z["flag_Q_violation"]).all()


@pytest.mark.parametrize("mode,rms_max,near5_max", [("Operating", 0.95, 0.15), ("Phase", 0.75, 0.13)])
def test_simulation_accuracy_random_setups(est, mode, rms_max, near5_max):
    """Independent simulation, random setups in the normal domain, known P (Q = Q(P))."""
    P, cond = SIM["P_" + mode] * 100, SIM["cond_" + mode]
    e = est.predict(SIM["Y_" + mode].astype(float), mode)["P_pct"] - P
    assert np.sqrt(np.mean(e ** 2)) < rms_max
    assert np.sqrt(np.mean(e[np.isin(cond, ["P=+0.05", "P=-0.05"])] ** 2)) < near5_max
    assert abs(e.mean()) < 0.1


def test_rejects_wrong_grid(est):
    f = est.frequency_grid("Operating")
    X = SIM["Y_Operating"][:2].astype(float)
    with pytest.raises(ValueError):
        est.predict(X, "Operating", freq_mhz=f + 0.01)
    with pytest.raises(ValueError):
        est.predict(X[:, :450], "Operating")
    with pytest.raises(ValueError):
        est.predict(X, "Unknown")


def test_output_contract_and_ssrf(est):
    X = SIM["Y_Phase"][:6].astype(float)
    tags = ["", "equilibrium", "ssRF", "ssrf-burn", "", ""]
    r = est.predict(X, "Phase", tags=tags)
    for k in ("P_pct", "sigma_noise_pp", "sigma_setup_pp", "sigma_eta_pp", "sigma_gain_pp", "sigma_covariate_pp",
              "sigma_qviol_pp", "sigma_all_pp", "alignment_bias_pp", "flag_out_of_range", "flag_Q_violation",
              "flag_hole_burnt_tag", "in_domain", "mode", "model_used", "P_equilibrium_pct", "P_holeburnt_pct", "sigma_holeburn_pp"):
        assert len(r[k]) == 6, k
    assert list(r["model_used"]) == ["equilibrium"] * 2 + ["holeburnt"] * 2 + ["equilibrium"] * 2 and r["in_domain"].all()
    np.testing.assert_array_equal(r["P_pct"], np.where(r["flag_hole_burnt_tag"], r["P_holeburnt_pct"], r["P_equilibrium_pct"]))
    assert (r["sigma_all_pp"] > 0).all() and (r["sigma_holeburn_pp"][2:4] > 0).all() and (r["sigma_holeburn_pp"][[0, 1, 4, 5]] == 0).all()


@pytest.mark.parametrize("mode,rms_max", [("Operating", 0.95), ("Phase", 0.80)])
def test_holeburnt_simulation_accuracy(est, mode, rms_max):
    """Independent hole-burnt simulation (known post-burn P): hole-burnt network on ssRF-tagged sweeps."""
    Y, P = HB["Y_" + mode].astype(float), HB["P_" + mode] * 100
    r = est.predict(Y, mode, tags=["ssRF"] * len(Y))
    np.testing.assert_allclose(r["P_pct"], HB["Pexp_" + mode], atol=1e-3)
    e, e_eq = r["P_pct"] - P, r["P_equilibrium_pct"] - P
    assert np.sqrt(np.mean(e ** 2)) < rms_max < np.sqrt(np.mean(e_eq ** 2))


def test_regression_gap_fill_synthetic():
    rng = np.random.default_rng(1)
    t = np.arange(800.0)
    truth = 45 + (2 - 45) * np.exp(-t / 150)
    q = 1 + 0.05 * rng.standard_normal(800)
    sd = np.full(800, 0.5)
    burst = np.zeros(800, bool); burst[300:340] = True
    q[burst] *= 6; sd[burst] *= 6
    P = truth + sd * rng.standard_normal(800)
    assert not quality_gate(q)[burst].any()
    o = regress_run(t, P, q, sd)
    assert o["n_rejected"] == burst.sum()
    assert np.sqrt(np.mean((o["P_regressed"] - truth) ** 2)) < 0.1
    assert np.abs(o["P_best"][burst] - truth[burst]).max() < 0.2
    assert np.sqrt(np.mean(((o["P_regressed"] - truth) / o["trend_sd_pp"]) ** 2)) < 3


def test_quality_score_flags_noisy_sweep():
    X = SIM["Y_Operating"][:40].astype(float).copy()
    q0 = quality_score(X)
    X[0] += 8 * np.median(q0) * np.random.default_rng(0).standard_normal(X.shape[1])
    assert not quality_gate(quality_score(X))[0]


def test_cli_roundtrip(tmp_path):
    import subprocess, sys, pandas as pd
    inp, out = tmp_path / "in.npz", tmp_path / "out.csv"
    np.savez(inp, X=SIM["Y_Phase"][:20].astype(float), mode=np.array(["Phase"] * 20))
    subprocess.run([sys.executable, "-m", "unh_pol_estimator", str(inp), str(out)], check=True, cwd=ROOT)
    np.testing.assert_allclose(pd.read_csv(out).P_pct.values, SIM["Pexp_Phase"][:20], atol=1e-3)


def _real_level(y, mode, est):
    """Simulated signal with the calibrated real readout level (test sweeps carry random readout offsets)."""
    from unh_pol_estimator.online import REF_COEF
    QB = est.modes[mode]["QB"]
    return y - (y @ QB) @ QB.T + QB @ np.asarray(REF_COEF[mode])


def _msg(y, fit_type="equilibrium", genesis_axis=True):
    n = len(y)
    f = 31.7 + 0.4 * (np.arange(n) / n - 0.5) if genesis_axis else np.linspace(31.5, 31.9, n)
    return dict(type="fit", ts="t0", fit_type=fit_type, raw=list(map(float, y)), freqs_mhz=list(map(float, f)))


@pytest.mark.parametrize("mode", ["Operating", "Phase"])
def test_online_matches_offline_both_axis_conventions(est, mode):
    on = AIOnline(estimator=est)
    for k in range(5):
        y = _real_level(SIM["Y_" + mode][k].astype(float), mode, est)
        for ax in (True, False):
            r = on.process(_msg(y, genesis_axis=ax))
            assert r["readout_mode"] == mode and abs(r["P_pct"] - SIM["Pexp_" + mode][k]) < 1e-3


def test_online_removes_replay_phase_gain(est):
    on = AIOnline(estimator=est)
    y = _real_level(SIM["Y_Phase"][3].astype(float), "Phase", est)
    r = on.process(_msg(y * VME_GAIN))
    assert "VME_GAIN_REMOVED" in r["warnings"] and abs(r["P_pct"] - SIM["Pexp_Phase"][3]) < 1e-3
    assert on.process(_msg(y * 200))["warnings"][-1] == "GAIN_MISMATCH"


def test_online_skips_and_refuses(est):
    on = AIOnline(estimator=est)
    y = _real_level(SIM["Y_Phase"][0].astype(float), "Phase", est)
    assert not on.process(_msg(y, fit_type="baseline"))["ok"]
    assert "GRID_NPTS_MISMATCH" in on.process(_msg(y[:400]))["warnings"]
    m = _msg(y); m["freqs_mhz"] = [f + 0.05 for f in m["freqs_mhz"]]
    assert "GRID_MISMATCH" in on.process(m)["warnings"]
    for ft, md in (("ssRF", None), ("hole-burnt", "ssRF"), ("freq-hopping", None), ("equilibrium", "ssRF")):
        m = _msg(y, fit_type=ft); m["mode"] = md
        r = on.process(m)
        assert r["ok"] and "HOLE_BURNT_MODEL" in r["warnings"] and r["model_used"] == "holeburnt", (ft, md)
        assert r["P_pct"] == r["P_holeburnt_pct"]


def test_scale_calibration_removes_scale_classes(est):
    from unh_pol_estimator import scale_from_reference, apply_scale_calibration
    r = est.predict(SIM["Y_Operating"][:10].astype(float), "Operating")
    k, sk = scale_from_reference([40.0, 41.0], [44.0, 45.1], [0.2, 0.2], [0.1, 0.1])
    assert abs(k - 1.1) < 1e-3 and 0 < sk < 0.01
    c = apply_scale_calibration(r, k, sk)
    np.testing.assert_allclose(c["P_pct"], k * r["P_pct"])
    assert (c["sigma_eta_pp"] == 0).all() and (c["sigma_gain_pp"] == 0).all()
    assert np.all(c["sigma_all_pp"] <= np.sqrt(r["sigma_all_pp"] ** 2 + c["sigma_scale_cal_pp"] ** 2) + 1e-12)


BL = np.load(os.path.join(FIX, "sim_blind_runs.npz"))


@pytest.fixture(scope="module")
def blind():
    from unh_pol_estimator import BlindPolarizationEstimator
    return BlindPolarizationEstimator()


@pytest.mark.parametrize("fit", range(5))
def test_blind_simulation_run(blind, fit):
    """Independent tutorial simulation, one run per true fit: right fit hypothesis, frozen outputs, accuracy."""
    o = blind.predict_run(BL["X"][fit].astype(float), R=BL["R"][fit].astype(float), freq_mhz=BL["f"])
    assert o["map_fit"] == fit and o["posterior"][fit] > 0.99
    np.testing.assert_allclose(o["P_pct"], BL["Pexp"][fit], atol=1e-3)
    assert np.sqrt(np.mean((o["P_pct"] - BL["P"][fit]) ** 2)) < 1.5


def test_blind_rejects_unh_grid(blind):
    with pytest.raises(ValueError):
        blind.predict_run(SIM["Y_Operating"][:20].astype(float))
    with pytest.raises(ValueError):
        blind.predict_run(BL["X"][0].astype(float), freq_mhz=BL["f"] + 0.01)


def test_live_plot_headless(tmp_path):
    from unh_pol_estimator import live_plot
    out = tmp_path / "live.png"
    live_plot.main(["--ai-port", "1", "--v44-port", "1", "--save", str(out), "--exit-after", "2"])
    assert out.exists()
