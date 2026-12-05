import json, os
import numpy as np
import pytest
from v43_online.v44 import V44Online, Inverter44, DOMAINS

CFG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "unh_2025-12_dbutanol_v44.json")


def _sweep(mode, P, dps=0.0, dl10=0.0):
    cfg = json.load(open(CFG)); c = cfg["modes"][mode]
    f = np.linspace(cfg["grid"]["f0_mhz"], cfg["grid"]["f1_mhz"], cfg["grid"]["npts"])
    inv = Inverter44(f, c["fixed_circuit"], c["params"], c["nphi"], 0.1, c["phase_bound"])
    th, sh = c["branches"][0]
    kw = inv.set_nuis([dl10, 0.0, dps]); u0 = inv.m.u(None, **kw)
    u = u0 + (inv.m.u(P, sh, **kw) - u0) * np.exp(1j * th)
    return (np.column_stack([u.real, u.imag, np.ones_like(u.real)]) @ np.array([c["coefnorm_ref"], 0.0, 0.1])).tolist()


@pytest.mark.parametrize("mode,P,dps", [("Phase", 0.44, 0.0), ("Phase", 0.44, 0.005), ("Operating", 0.47, 0.01), ("Operating", -0.3, 0.0)])
def test_v44_recovers_P_with_circuit_drift(mode, P, dps):
    e = V44Online(CFG, readout=mode)
    r = e.process(dict(type="fit", fit_type="equilibrium", freqs_mhz=None, raw=_sweep(mode, P, dps=dps)))
    assert r["ok"] and r["version"] == "V4.4"
    if dps == 0.0:
        assert abs(r["P_V44_pct"] - 100 * P) < 0.2
        assert r["estimator"] == "V4.4" and r["P_pct"] == r["P_V44_pct"] and "P_V43_pct" not in r
    assert abs(r["P_circfree_pct"] - 100 * P) < 0.3      # free-circuit diagnostic tracks the drift
    assert ("CIRCUIT_OR_Q_DEGENERACY" in r["warnings"]) == (abs(r["dP_circ_pp"]) > 1.0)


def test_domain_table_matches_reference():
    assert DOMAINS["L0_nH"]["nominal"] == 50.0 and DOMAINS["phi0_deg"]["extended"] == 10.0


def test_v44_auto_readout_diagnostic_matches_selected_mode():
    e = V44Online(CFG, readout="auto")
    r = e.process(dict(type="fit", fit_type="equilibrium", freqs_mhz=None, raw=_sweep("Phase", 0.44)))
    assert r["ok"] and r["readout_mode"] == "Phase"
    assert abs(r["P_circfree_pct"] - r["P_V44_pct"]) < 0.5


def test_listener_estimator_option():
    from v43_online import listener
    assert set(listener.DEFAULT_CONFIG) == {"v43", "v44", "v45"} and all(os.path.exists(p) for p in listener.DEFAULT_CONFIG.values())
