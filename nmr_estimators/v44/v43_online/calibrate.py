"""Per-cool-down V4.3 calibration from raw data_record sweeps (the offline UNH Dec-2025 procedure, one module).

Steps per readout mode:
  1. circuit fit on the median baseline sweep (off-resonance field, no NMR): tune capacitance, phase slope/curvature, cable length;
  2. joint K-anchor calibration of material + circuit on equilibrium sweeps (raw sweeps, full circuit, no baseline subtraction);
  3. anchor-restart rule: an anchor whose residual is >5x the median and >10 sigma is refitted from its good neighbours;
  4. per-sweep fixed-Q fits on the calibrated model -> signal-phase branches, residual and gain references for the online config.
Phase mode is calibrated first (staged from the seed fits, both P signs); Operating starts from the Phase material
(the Dec-2025 Operating data cannot be calibrated from the generic starts). With --init, both modes start from a previous config."""
import json, os
import numpy as np
from scipy.optimize import least_squares
from scipy.ndimage import median_filter
from .model.fastmodel import Model
from .inversion import Inverter

HERE = os.path.dirname(os.path.abspath(__file__))
MAT = ['split_mhz', 'g', 'eta', 'od_split_ratio', 'eta_od', 'od_fraction', 'log10_signal_scale_cgs']
CIR = ['log10_tune_capacitance_pf', 'phase_slope_rad_per_mhz', 'phase_curvature_rad_per_mhz2']
LB0 = dict(split_mhz=.045, g=.004, eta=0, od_split_ratio=1.05, eta_od=0, od_fraction=0, log10_signal_scale_cgs=-6,
           log10_tune_capacitance_pf=1, phase_slope_rad_per_mhz=-3, phase_curvature_rad_per_mhz2=-15)
UB0 = dict(split_mhz=.085, g=.2, eta=.25, od_split_ratio=2.5, eta_od=.5, od_fraction=.4, log10_signal_scale_cgs=1,
           log10_tune_capacitance_pf=3.30103, phase_slope_rad_per_mhz=3, phase_curvature_rad_per_mhz2=15)
TUNE_FIX_HALFWIDTH = 0.005     # Operating: tune capacitance held to the baseline fit (log10 pF)


def seed_fits():
    return json.load(open(os.path.join(HERE, 'assets', 'seed_fits.json')))['fits']


# ---------------------------------------------------------------- data ---------------------------------------------
def read_record(path, tags=None, baseline_dfield_t=0.05, classifier=(20.0, 2.0)):
    """data_record_*.csv (tab separated) -> f [MHz], X [n, npts] raw DAQ units, meta DataFrame(timestamp, t_s, field_t, mode, tag).
    tags: CSV with timestamp,mode,tag (e.g. UNH main_results.csv); sweeps not listed are dropped.
    Without tags: mode from the signal mean/std ratio, tag 'baseline' if the field is > baseline_dfield_t from the median field,
    else 'equilibrium' (pass tags to separate ssRF / hole-burnt sweeps, which must not enter the calibration)."""
    import pandas as pd
    if open(path).read(1) == '{':
        return _read_pynmr(path, tags, baseline_dfield_t, classifier)
    h = open(path).readline().rstrip('\n').split('\t')
    i0 = h.index('NMR')
    d = pd.read_csv(path, sep='\t', header=None, skiprows=1, low_memory=False)
    n = int(pd.to_numeric(d.iloc[:, h.index('NMR Number')]).iloc[0])
    X = d.iloc[:, i0:i0 + n].apply(pd.to_numeric, errors='coerce').values
    fc = float(d.iloc[0, h.index('NMR Central Freq (MHz)')]); sp = float(d.iloc[0, h.index('NMR Freq Span (MHz)')])
    f = np.linspace(fc - sp / 2, fc + sp / 2, n)
    ts = d.iloc[:, 0].astype(str).str.strip()
    M = pd.DataFrame(dict(timestamp=ts.values, field_t=pd.to_numeric(d.iloc[:, h.index('Central Mag Field (T)')], errors='coerce').values))
    tt = pd.to_datetime(M.timestamp, format='%m/%d/%Y %I:%M:%S %p', errors='coerce')
    M['t_s'] = (tt - tt.min()).dt.total_seconds().values
    if tags is not None:
        T = pd.read_csv(tags)[['timestamp', 'mode', 'tag']].drop_duplicates('timestamp')
        T['timestamp'] = T.timestamp.astype(str).str.strip()
        M = M.reset_index().merge(T, on='timestamp', how='inner').set_index('index')
    else:
        ratio = np.abs(np.nanmean(X, 1)) / np.maximum(np.nanstd(X, 1), 1e-30)
        M['mode'] = np.where(ratio >= classifier[0], 'Phase', np.where(ratio <= classifier[1], 'Operating', 'ambiguous'))
        fmed = np.nanmedian(M.field_t)
        M['tag'] = np.where(np.abs(M.field_t - fmed) > baseline_dfield_t, 'baseline', 'equilibrium')
    keep = M.index.values
    ok = np.all(np.isfinite(X[keep]), 1)
    return f, X[keep[ok]], M[ok].reset_index(drop=True)


def _read_pynmr(path, tags, baseline_dfield_t, classifier):
    """PyNMR event file (one JSON event per line: freq_list, phase, stop_time, epics_reads...). raw = averaged phase sweep.
    timestamp = the event stop_time string; tags files must use the same strings. No field readback: give tags for baselines."""
    import pandas as pd
    E = [json.loads(l) for l in open(path) if l.strip().startswith('{')]
    f = np.asarray(E[0]['freq_list'], float)
    E = [e for e in E if len(e.get('phase', [])) == len(f) and np.allclose(e['freq_list'], f)]
    X = np.array([e['phase'] for e in E], float)
    M = pd.DataFrame(dict(timestamp=[str(e.get('stop_time')) for e in E], field_t=np.nan,
                          t_s=[float(e.get('stop_stamp', 0)) - float(E[0].get('stop_stamp', 0)) for e in E]))
    if tags is not None:
        T = pd.read_csv(tags)[['timestamp', 'mode', 'tag']].drop_duplicates('timestamp')
        M = M.reset_index().merge(T.astype({'timestamp': str}), on='timestamp', how='inner').set_index('index')
    else:
        ratio = np.abs(X.mean(1)) / np.maximum(X.std(1), 1e-30)
        M['mode'] = np.where(ratio >= classifier[0], 'Phase', np.where(ratio <= classifier[1], 'Operating', 'ambiguous'))
        M['tag'] = 'equilibrium'
    keep = M.index.values
    return f, X[keep], M.reset_index(drop=True)


def sweep_noise(x):
    """Per-bin white noise from second differences along frequency."""
    return float(1.4826 * np.median(np.abs(np.diff(x, 2, axis=-1))) / np.sqrt(6))


def good_sweeps(x):
    """Excludes tone-contaminated / bursty sweeps only (fast real P changes must stay in)."""
    med = median_filter(x, size=(11, 1), mode='nearest'); res = x - med
    sig_f = 1.4826 * np.median(np.abs(np.diff(res, 2, axis=1)), axis=1) / np.sqrt(6) + 1e-9 * np.std(x)
    gauss = sig_f / np.median(sig_f)
    F = np.abs(np.fft.rfft(res - res.mean(1, keepdims=True), axis=1))**2
    tone = F[:, 3:].max(1) / np.maximum(F[:, 3:].sum(1), 1e-300)
    tz = (tone - np.median(tone)) / (1.4826 * np.median(np.abs(tone - np.median(tone))) + 1e-12)
    gauss = np.where(tz > 6, np.maximum(gauss, 9.0), gauss)
    return gauss < 5


def amp_proxy(x, good):
    """Monotone signal-amplitude proxy along the series (projection on the high-passed end-minus-start difference), 0..1."""
    fb = np.arange(x.shape[1]); g = np.flatnonzero(good)
    d = x[g[-50:]].mean(0) - x[g[:50]].mean(0); d -= np.polyval(np.polyfit(fb, d, 3), fb)
    a = np.clip((x - x[g[:50]].mean(0)) @ d / (d @ d), 0, None)
    return np.clip(np.nan_to_num(a / max(np.nanquantile(a[good], 0.98), 1e-30)), 0, 1.5)


# ---------------------------------------------------------------- step 1: circuit from baselines -------------------
def fixed_circuit(seed, fref_hz, cable_m=None):
    fc = dict(seed['fixed_circuit']); L0 = fc['cable_length_m'] * fc['reference_hz'] / fref_hz
    fc['reference_hz'] = fref_hz; fc['cable_length_m'] = L0 if cable_m is None else float(cable_m)
    return fc


def fit_baseline(f, y, sig, center_mhz, seed=None):
    """Circuit-only fit of the median baseline sweep: theta = (log10 tune pF, phase slope, phase curvature, cable m)."""
    seed = seed or seed_fits()[0]; fref = 1e6 * float(np.mean(f[[0, -1]]))
    p = dict(seed['parameters'], center_mhz=center_mhz)
    L0 = fixed_circuit(seed, fref)['cable_length_m']

    def basis(th):
        l10, ps, pc, L = th
        m = Model(f, fixed_circuit(seed, fref, L), dict(p, log10_tune_capacitance_pf=l10), nphi=8, dx=0.2)
        u = m.u(None, phase_slope=ps, phase_curv=pc); return np.column_stack([u.real, u.imag, np.ones_like(f)])

    def resid(th):
        B = basis(th); return (B @ np.linalg.lstsq(B, y, rcond=None)[0] - y) / sig
    best = None
    for l10 in np.linspace(1.2, 3.25, 12):
        for dL in (-0.1, 0, 0.1):
            r = least_squares(resid, [l10, 0, 0, L0 + dL], bounds=([1, -3, -10, L0 * .8], [3.30103, 3, 10, L0 * 1.2]),
                              x_scale='jac', max_nfev=200)
            if best is None or r.cost < best.cost:
                best = r
    th = best.x.tolist()
    return dict(theta=th, qrms=float(np.sqrt(np.mean(best.fun**2))), fixed_circuit=fixed_circuit(seed, fref, th[3]),
                cable_at_bound=bool(min(th[3] - L0 * .8, L0 * 1.2 - th[3]) < 1e-3 * L0))


# ---------------------------------------------------------------- step 2: joint calibration -------------------------
class _Cached:
    def __init__(s, f, fc, p, nphi=64, dx=0.1):
        s.m = Model(f, fc, p, nphi, dx); s.key = tuple(p[k] for k in MAT)

    def get(s, p):
        k = tuple(p[k] for k in MAT)
        if k != s.key:
            s.m.set_material(p); s.key = k
        s.m.set_tune(p['log10_tune_capacitance_pf']); return s.m


def anchors(x, good, K, n=25):
    N = len(x); idx = np.flatnonzero(good); out = []
    for c in np.linspace(0.06 * N, 0.94 * N, K).astype(int):
        i = idx[np.argsort(np.abs(idx - c))[:n]]; i.sort()
        md = np.median(x[i], 0); dd = np.sqrt(np.mean((x[i] - md)**2, 1))
        out.append(i[dd < 1.25 * np.median(dd)])          # robust anchor: drop sweeps far from the anchor median
    return out


def joint_calibrate(f, x, good, sig, P0, p0, fc, K, phb, staged, sh_init=0.0, ph_init=0.0, tune_fix=None,
                    nphi=64, max_nfev=400, verbose=None):
    """K-anchor joint fit: material + circuit shared, per-anchor P, field shift and signal phase.
    staged=True: tune grid + shift scan + staged circuit/scale fits from the seed (cold start); False: warm start from p0."""
    lbd, ubd = dict(LB0), dict(UB0)
    if tune_fix is not None:
        lbd['log10_tune_capacitance_pf'] = tune_fix - TUNE_FIX_HALFWIDTH; ubd['log10_tune_capacitance_pf'] = tune_fix + TUNE_FIX_HALFWIDTH
        p0 = dict(p0, log10_tune_capacitance_pf=tune_fix)
    C = _Cached(f, fc, p0, nphi)
    anc = anchors(x, good, K); Y = np.array([x[i].mean(0) for i in anc])
    P0a = np.nan_to_num(np.array([P0[i].mean() for i in anc]))
    names = MAT + CIR; nm = len(names)
    lb = np.array([lbd[k] for k in names] + [-.95] * K + [-.25] * K + [-phb] * K)
    ub = np.array([ubd[k] for k in names] + [.95] * K + [.25] * K + [phb] * K)
    th0 = np.clip(np.array([p0[k] for k in names] + list(np.clip(P0a, -.9, .9)) + [sh_init] * K + [ph_init] * K), lb + 1e-9, ub - 1e-9)
    wts = np.array([np.sqrt(len(a)) / sig for a in anc])

    def unpack(th):
        p = dict(p0); p.update(dict(zip(names, th[:nm]))); return p, th[nm:nm + K], th[nm + K:nm + 2 * K], th[nm + 2 * K:]

    def resid(th):
        p, P, sh, ph = unpack(th); m = C.get(p)
        kw = dict(phase_slope=p['phase_slope_rad_per_mhz'], phase_curv=p['phase_curvature_rad_per_mhz2']); u0 = m.u(None, **kw)
        out = []
        for k in range(K):
            u = u0 + (m.u(P[k], sh[k], **kw) - u0) * np.exp(1j * ph[k])
            B = np.column_stack([u.real, u.imag, np.ones_like(u.real)])
            out.append((B @ np.linalg.lstsq(B, Y[k], rcond=None)[0] - Y[k]) * wts[k])
        return np.concatenate(out)

    def fit_sub(ii, nfev):
        def r2(sub):
            th = th0.copy(); th[ii] = sub; return resid(th)
        return least_squares(r2, np.clip(th0[ii], lb[ii] + 1e-9, ub[ii] - 1e-9), bounds=(lb[ii], ub[ii]),
                             x_scale='jac', diff_step=1e-6, max_nfev=nfev)

    def stage(free, tune_grid=None, nfev=60):
        ii = [names.index(k) for k in free]; best = None
        for l10 in (tune_grid if tune_grid is not None else [None]):
            if l10 is not None:
                th0[names.index('log10_tune_capacitance_pf')] = l10
            r = fit_sub(ii, nfev)
            if best is None or r.cost < best.cost:
                best = r
        th0[ii] = best.x
    i0 = nm + K
    if staged:
        grid = None if tune_fix is not None else np.linspace(1.2, 3.25, 10)
        stage(CIR, grid); best = None
        for shc in np.arange(-0.12, 0.12, 0.004):
            th = th0.copy(); th[i0:i0 + K] = shc; c = np.sum(resid(th)**2)
            if best is None or c < best[0]:
                best = (c, shc)
        th0[i0:i0 + K] = best[1]
        stage(CIR, None if tune_fix is not None else np.linspace(1.2, 3.25, 6)); stage(CIR + ['log10_signal_scale_cgs'])
    th0[:nm + 2 * K] = fit_sub(np.arange(nm + 2 * K), max_nfev).x      # converge with signal phases held, then free them
    res = least_squares(resid, th0, bounds=(lb, ub), x_scale='jac', diff_step=1e-6, max_nfev=max_nfev)
    p, P, sh, ph = unpack(res.x); qrms = np.sqrt(np.mean(res.fun.reshape(K, -1)**2, 1))
    act = [n for n, v, l, u in zip(names, res.x[:nm], lb, ub) if min(v - l, u - v) < 1e-3 * (u - l)]
    return dict(params={k: float(v) for k, v in p.items()}, fixed_circuit=fc, nphi=nphi, cost=float(res.cost),
                anchor_events=[a.tolist() for a in anc], anchor_P=P.tolist(), anchor_shift=sh.tolist(),
                anchor_phase=ph.tolist(), anchor_qrms=qrms.tolist(), active_bounds=act, phase_bound=phb)


def anchor_restart(f, x, good, sig, c, phb, tune_fix=None):
    """Step 3: anchors stuck far above the others (wrong-sign / wrong-branch local minima) are restarted from their neighbours."""
    aq = np.array(c['anchor_qrms']); bad = (aq > 5 * np.median(aq)) & (aq > 10)
    c['n_restart'] = 0
    if not bad.any():
        return c
    ta = np.array([np.mean(e) for e in c['anchor_events']]); P = np.interp(np.arange(len(x)), ta[~bad], np.array(c['anchor_P'])[~bad])
    c2 = joint_calibrate(f, x, good, sig, P, c['params'], c['fixed_circuit'], len(aq), phb, False,
                         float(np.median(np.array(c['anchor_shift'])[~bad])), float(np.median(np.array(c['anchor_phase'])[~bad])), tune_fix)
    c2['n_restart'] = int(bad.sum())
    return c2 if c2['cost'] < c['cost'] else dict(c, n_restart=int(bad.sum()))


# ---------------------------------------------------------------- step 4: per-sweep fits -> online references ------
def sweep_fits(f, x, c, sig, ev_phase_bound):
    """Fixed-Q fit of every sweep, started from the anchor-interpolated P and the median anchor shift/phase;
    then a branch multistart (as the online estimator). Returns per-sweep arrays and the online references."""
    inv = Inverter(f, c['fixed_circuit'], c['params'], c['nphi'], 0.1, ev_phase_bound)
    ta = np.array([np.mean(e) for e in c['anchor_events']]); o = np.argsort(ta); n = len(x)
    P0 = np.interp(np.arange(n), ta[o], np.array(c['anchor_P'])[o])
    sh0 = float(np.median(c['anchor_shift'])); th = float(np.median(c['anchor_phase']))
    R = []
    for i in range(n):
        r = inv.fit_fixed_q(x[i], P0[i], sh0, th, sig); R.append(r)
        if r['qrms'] < 1.5:
            th = r['phase']
    q = np.array([r['qrms'] for r in R]); hi = q > np.median(q)
    ph = np.array([r['phase'] for r in R]); sh = np.array([r['shift'] for r in R])
    branches = [[float(np.median(ph[hi])), float(np.median(sh[hi]))], [float(np.median(ph[~hi])), float(np.median(sh[~hi]))]]
    out = []
    for i, r in enumerate(R):
        best = r
        for dP in (-0.03, 0.0, 0.03):
            for th0, s0 in [(r['phase'], r['shift'])] + [tuple(b) for b in branches]:
                rr = inv.fit_fixed_q(x[i], r['P'] + dP, s0, th0, sig)
                if rr['qrms'] < best['qrms']:
                    best = rr
        out.append(best)
    return out, branches


def calibrate_mode(f, x, sig, center_mhz, base, init=None, init_shift=None, init_phase=None, tune_fix=None,
                   K=8, phb=0.4, signs=(1, -1), seeds=(0,), P0=None, log=print):
    """Steps 2-3 for one mode. init: params dict for a warm start (Phase material or a previous config); otherwise staged cold
    starts from the seed fits over `signs` x `seeds`. Returns the lowest-cost calibration."""
    good = good_sweeps(x); a = amp_proxy(x, good); fc = base['fixed_circuit']
    l10, ps, pc, _ = base['theta']; starts = []
    if init is None:
        for sd in seeds:
            p0 = dict(seed_fits()[sd]['parameters'], center_mhz=center_mhz, log10_tune_capacitance_pf=l10,
                      phase_slope_rad_per_mhz=ps, phase_curvature_rad_per_mhz2=pc)
            for s in signs:
                starts.append((f'seed{sd}{"+" if s > 0 else "-"}', p0, s * 0.45 * a if P0 is None else s * P0, True, 0.0, 0.0))
    else:
        for ph in np.atleast_1d(init_phase if init_phase is not None else 0.0):
            for s in signs:
                starts.append((f'init ph={ph:+.2f}{"+" if s > 0 else "-"}', init, s * (0.45 * a if P0 is None else P0), False,
                               init_shift or 0.0, float(ph)))
    best = None
    for name, p0, Pi, staged, s0, ph0 in starts:
        c = joint_calibrate(f, x, good, sig, Pi, p0, fc, K, phb, staged, s0, ph0, tune_fix)
        c['start'] = name
        log('    start %-18s cost/anchor %9.0f  anchor P %+.3f..%+.3f  anchor resid/noise %.1f..%.1f' %
            (name, c['cost'] / K, min(c['anchor_P']), max(c['anchor_P']), min(c['anchor_qrms']), max(c['anchor_qrms'])))
        if best is None or c['cost'] < best['cost']:
            best = c
    best = anchor_restart(f, x, good, sig, best, phb, tune_fix)
    if best['n_restart']:
        log('    anchor restart on %d anchors' % best['n_restart'])
    best['good'] = good.tolist()
    return best
