"""The online fitter reads a line received either way up (Elena Long, 2026-12-09).

The JLab PyNMR's line is upside down compared with the LabVIEW DAQ's (every
voltage x -1).  ``scale`` may now be negative: Update Constants fits its sign
(the signal's polarity) and the per-line fits hold it.  Update Constants also
starts from negative P, so a negatively polarized plateau calibrates too.

Model lines from the d-butanol preset (the deuteron lineshape of
online_fitter/vendored/deuteron_model.py) plus white noise, seeded.  Update
Constants is slow (~15 s a full fit), so two cases run end to end: P = +40%
received x-1 (the PyNMR) and P = -40% received x+1 (negative P); Update
Constants on 10 lines, then a fit of a new one, must give the true P.  The
quick fits that pick the polarity (~0.1 s) are checked for all four cases.
Also: the calibration is saved by constants_store and reloads.
"""

import json

import numpy as np
import pytest

from online_fitter import constants_store as CS
from online_fitter import engine as E
from online_fitter import protocol

dm = E.dm
CENTRE, SPAN, NPTS = 32.28, 0.4, 451
NOISE_V = 8e-4                       # white noise per bin (2026-06 Operating mode)
SEED = 20261209


def _truth():
    preset = dm.MATERIALS[E.MATERIAL_ALIASES["d-butanol"]]
    f = protocol.freq_axis(CENTRE, SPAN, NPTS)
    base = {k: float(preset[k]) for k in E.BASE_KEYS["double"] if k != "phase"}
    base["omegD"] = CENTRE
    base["phase"] = 0.0
    fm = dm.FastModel(f, base, "double", with_cube=False)
    return f, fm, base


def _lines(P, polarity, n, rng):
    f, fm, base = _truth()
    r = E._r_from_P(P) if P >= 0 else 1.0 / E._r_from_P(-P)
    clean = fm.real(r, base["scale"], 0.0) + dm.cubic(f, 0.0, 0.01, -0.02, 0.05)
    return f, [polarity * (clean + rng.normal(0.0, NOISE_V, f.size)) for _ in range(n)]


def _calibrated(P, polarity, rng):
    f, lines = _lines(P, polarity, 11, rng)
    eng = E.FitEngine("d-butanol")
    for line in lines[:10]:
        eng.fit_line(f, line, E.MODE_EQUILIBRIUM, span=SPAN, centfreq=CENTRE)
    uc = eng.update_constants()
    out = eng.fit_line(f, lines[10], E.MODE_EQUILIBRIUM, span=SPAN, centfreq=CENTRE)
    return eng, uc, out, f, lines[10]


@pytest.fixture(scope="module")
def cases():
    rng = np.random.default_rng(SEED)
    return {(P, pol): _calibrated(P / 100.0, pol, rng) for P, pol in ((40, -1), (-40, 1))}


@pytest.mark.parametrize("P, polarity", ((40, -1), (-40, 1)))
def test_update_constants_and_line_fits_read_P_either_way_up(cases, P, polarity):
    _eng, uc, out, _f, _line = cases[(P, polarity)]
    assert uc["P"] == pytest.approx(P, abs=1.5)
    assert uc["polarity"] == polarity                       # the scale's sign is the polarity
    assert out["P_fit"] == pytest.approx(P, abs=2.0)
    assert out["P_area"] == pytest.approx(P, abs=2.0)
    assert abs(out["phase_deg"]) < 30                        # never a phase pinned at its bound
    assert not out.get("warning")


@pytest.mark.parametrize("P", (40, -40))
@pytest.mark.parametrize("polarity", (1, -1))
def test_the_quick_fits_pick_the_polarity_and_the_sign_of_P(P, polarity):
    """What Update Constants starts its full fit from, for all four cases."""
    rng = np.random.default_rng(SEED + 1)
    f, lines = _lines(P / 100.0, polarity, 10, rng)
    avg = np.mean(lines, axis=0)
    preset = dm.MATERIALS[E.MATERIAL_ALIASES["d-butanol"]]
    fits = {sign: E._quick_fit(f, avg, "double", CENTRE, preset, sign) for sign in (1, -1)}
    best = min(fits, key=lambda k: fits[k][0])
    assert best == polarity
    assert 100 * dm.ratio_P(fits[best][1]["r"]) == pytest.approx(P, abs=3.0)


def test_scale_may_be_negative_in_the_full_fit_only_by_sign():
    _func, names, _p0, lo, hi = E.fd.fitter_spec("double", True, CENTRE, phase_lim=E.fd.PHASE_LIM)
    k = names.index("scale")
    assert lo[k] == -hi[k] < 0 < hi[k]                       # same magnitude bound either sign
    assert hi[names.index("r")] == E.FULL_FIT_R_MAX


def test_saved_calibration_reloads_into_a_fresh_engine(cases, tmp_path):
    eng, uc, out, f, line = cases[(40, -1)]
    path = CS.save(tmp_path, eng.export_constants(), uc, now=1_765_300_000.0)
    found, doc = CS.newest(tmp_path, "d-butanol")
    assert found == path and doc["constants"]["CC"] == pytest.approx(eng._CC)
    assert doc["constants"]["params"]["scale"] < 0                       # the polarity travels with it
    fresh = E.FitEngine("d-butanol")
    fresh.import_constants(doc["constants"])
    again = fresh.fit_line(f, line, E.MODE_EQUILIBRIUM, span=SPAN, centfreq=CENTRE)
    assert again["P_fit"] == pytest.approx(out["P_fit"], abs=0.05)
    assert again["P_area"] == pytest.approx(out["P_area"], abs=0.05)
    assert fresh.const_source == "imported"


def test_constants_store_keeps_every_file_and_picks_the_newest(tmp_path):
    payload = {"material": "d-butanol", "CC": 1.0}
    a = CS.save(tmp_path, payload, now=1_765_300_000.0)
    b = CS.save(tmp_path, dict(payload, CC=2.0), now=1_765_300_000.0)     # same second
    c = CS.save(tmp_path, dict(payload, material="ND3", CC=3.0), now=1_765_300_060.0)
    assert len({a, b, c}) == 3 and all(p.exists() for p in (a, b, c))   # never overwritten
    assert CS.newest(tmp_path)[1]["constants"]["CC"] == 3.0
    assert CS.newest(tmp_path, "d-butanol")[1]["constants"]["CC"] == 2.0
    assert CS.newest(tmp_path, "d-propanediol") == (None, None)
    (tmp_path / "fitter_constants_29990101T000000Z.json").write_text("not json")
    (tmp_path / "fitter_constants_29990102T000000Z.json").write_text(json.dumps({"format": "other"}))
    assert CS.newest(tmp_path)[1]["constants"]["CC"] == 3.0             # foreign files skipped
    assert CS.newest(tmp_path / "missing") == (None, None)
    with pytest.raises(ValueError):
        CS.save(tmp_path, None)
    assert not list(tmp_path.glob("*.part"))


def test_live_start_scripts_pass_the_constants_folder_and_the_sim_does_not():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    start = (root / "start_cooldown" / "start.sh").read_text(encoding="utf-8")
    assert "--constants-dir" in start and "archive/events/ssrf/fitter_constants" in start
    ssrf = (root / "scripts" / "start_ssrf_physical.sh").read_text(encoding="utf-8")
    assert "--constants-dir '$FIT_CONSTANTS_DIR'" in ssrf and "default_dir()" in ssrf
    sim = (root / "cooldown_sim" / "cli_run.py").read_text(encoding="utf-8")
    assert "--constants-dir" not in sim
