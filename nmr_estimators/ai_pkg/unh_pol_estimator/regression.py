"""Per-run trend regression of per-sweep P, V4.3 `pool43` style (post-estimator; nothing is deleted).

1. Spectrum-quality gate: z = (q - median) / max(1.4826 MAD, 0.02 median); sweeps with z > 6 are rejected
   from the fit. q comes from the spectrum only (quality_score), never from P.
2. Model-free robust local-linear trend in sweep index; bandwidth chosen by leave-one-out from H_GRID;
   bisquare weights (c = 4.685) with a noise floor, so valid-but-noisy sweeps are down-weighted, not removed.
3. Rejected / zero-weight runs of sweeps are gap-filled from up to 35 trusted sweeps on each side.
trend_sd_pp is the statistical band only (inflated for AR(1) residual correlation). Common-mode
scale/setup/alignment errors from the per-sweep class table pass through regression unchanged.
"""
import numpy as np

H_GRID = (1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 60)
Z_REJECT = 6.0
MAD_FLOOR = 0.02
BISQUARE_C = 4.685
ROBUST_ITERS = 3
ANCHORS = 35


def quality_score(X):
    """Per-sweep high-frequency noise estimate [V]: robust SD of the third difference (smooth signal removed)."""
    d = np.diff(np.atleast_2d(np.asarray(X, float)), n=3, axis=1) / np.sqrt(20.0)
    return 1.4826 * np.median(np.abs(d - np.median(d, 1, keepdims=True)), 1)


def quality_gate(q, z=Z_REJECT, floor=MAD_FLOOR):
    q = np.asarray(q, float)
    med = np.median(q)
    mad = max(1.4826 * np.median(np.abs(q - med)), floor * abs(med), 1e-300)
    return (q - med) / mad <= z


def _local_linear(e, p, w, h, exclude_self=False):
    n = len(e)
    fit, lev = np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n):
        m = (np.abs(e - e[i]) <= h) & (w > 0)
        if exclude_self:
            m[i] = False
        if m.sum() < 3:
            continue
        X = np.column_stack([np.ones(m.sum()), e[m] - e[i]])
        W = w[m]
        A = np.linalg.pinv((X * W[:, None]).T @ X) @ (X * W[:, None]).T
        fit[i] = A[0] @ p[m]
        lev[i] = np.sqrt(np.sum(A[0] ** 2))
    return fit, lev


def _loo(e, p, w, h, sfloor):
    pred = _local_linear(e, p, w, h, exclude_self=True)[0]
    ok = (w > 0) & np.isfinite(pred)
    if ok.sum() < 3:
        return np.inf
    r = (p - pred)[ok]
    s = max(1.4826 * np.median(np.abs(r)), sfloor)
    return float(np.mean(np.minimum(r * r, (4 * s) ** 2)))


def _segments(mask):
    v = np.flatnonzero(mask)
    if not len(v):
        return []
    return [(int(g[0]), int(g[-1])) for g in np.split(v, np.flatnonzero(np.diff(v) > 1) + 1)]


def regress_run(t, P, quality=None, sigma_pp=None):
    """t: sweep times (ordering only); P: per-sweep P [%]; quality: quality_score per sweep (optional);
    sigma_pp: per-sweep noise sigma (optional, used as robust-scale floor).
    Returns dict: quality_ok, robust_weight, P_regressed, trend_sd_pp, P_best (input order) + bandwidth, counts."""
    t = np.asarray(t, float)
    o = np.argsort(t, kind="stable")
    y = np.asarray(P, float)[o]
    n = len(y)
    e = np.arange(n, dtype=float)
    ok = np.isfinite(y)
    if quality is not None:
        ok &= quality_gate(np.asarray(quality, float)[o])
    if ok.sum() < 12:
        raise ValueError("too few quality-approved sweeps for regression")
    yy = np.where(np.isfinite(y), y, 0.0)
    d = np.diff(yy[ok])
    sfloor = float(np.nanmedian(sigma_pp)) if sigma_pp is not None else 0.5 * 1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2)
    w0 = ok.astype(float)
    scores = {h: _loo(e, yy, w0, h, sfloor) for h in H_GRID if h < n / 2}
    h = min(scores, key=scores.get)
    w = w0.copy()
    fit = _local_linear(e, yy, w, h)[0]
    for _ in range(ROBUST_ITERS):
        r = yy - fit
        rr = r[ok & np.isfinite(r)]
        s = max(1.4826 * np.median(np.abs(rr)), sfloor)
        u = r / (BISQUARE_C * s)
        w = w0 * np.where(np.abs(u) < 1, 1 - u * u, 0.0) ** 2
        w = np.where(np.isfinite(w), w, 0.0)
        fit, lev = _local_linear(e, yy, w, h)
    trust = ok & (w >= 0.5) & np.isfinite(fit)
    res = (yy - fit)[trust]
    s = float(np.sqrt(np.mean(res ** 2)))
    rho = float(np.clip(np.corrcoef(res[:-1], res[1:])[0, 1], 0, .95)) if trust.sum() > 4 else 0.0
    infl = np.sqrt((1 + rho) / (1 - rho))
    out_fit, band = fit.copy(), s * lev * infl
    for a, b in _segments(~trust):
        tr = np.flatnonzero(trust)
        pts = np.concatenate([tr[tr < a][-ANCHORS:], tr[tr > b][:ANCHORS]])
        if len(pts) < 6:
            continue
        x = np.arange(a, b + 1, dtype=float)
        width = max(35.0, .5 * (b - a + 1) + 25.0)
        ww = 1 / (1 + (np.abs(pts - .5 * (a + b)) / width) ** 2)
        X = np.column_stack([np.ones(len(pts)), pts - .5 * (a + b)])
        A = np.linalg.pinv((X * ww[:, None]).T @ X) @ (X * ww[:, None]).T
        Xp = np.column_stack([np.ones(len(x)), x - .5 * (a + b)])
        H = Xp @ A
        out_fit[a:b + 1] = H @ yy[pts]
        band[a:b + 1] = s * infl * np.sqrt(np.sum(H ** 2, 1))
    inv = np.empty_like(o)
    inv[o] = np.arange(n)
    res = dict(quality_ok=ok, robust_weight=w, P_regressed=out_fit, trend_sd_pp=band, P_best=np.where(ok, y, out_fit))
    res = {k: v[inv] for k, v in res.items()}
    res.update(bandwidth_sweeps=h, sweep_sd_pp=s, ar1_rho=rho, n_rejected=int((~ok).sum()), n_downweighted=int((ok & (w < .5)).sum()))
    return res
