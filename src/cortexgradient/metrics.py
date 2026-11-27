"""Scan-level gradient measures used in the manuscript.

g1_range          range (max - min) of the aligned principal gradient over all vertices (gradient range)
g3_dispersion     root-mean-square distance of the vertices from their centroid in the space of the first three
                  diffusion coordinates at diffusion time t = 1 (gradient dispersion)
network_rank_slope  least-squares slope of the network means of the aligned principal gradient against the rank of
                  the networks in the group reference (gradient slope)
"""
import numpy as np

NETWORKS = ['Vis', 'SomMot', 'DorsAttn', 'SalVentAttn', 'Limbic', 'Cont', 'Default']


def g1_range(aligned):
    """Range and related summaries of the first aligned gradient (whole cortex)."""
    v = aligned[:, 0]
    return dict(G1_range=float(np.ptp(v)), G1_range_95_5=float(np.diff(np.percentile(v, [5, 95]))[0]),
                G1_mean=float(v.mean()), G1_SD=float(v.std(ddof=1)), G1_min=float(v.min()), G1_max=float(v.max()))


def coordinates(raw, t):
    """First three diffusion coordinates of a scan's own embedding at diffusion time t (t = 0: mu/(1-mu))."""
    mu = raw['eigenvalues'][1:4]
    v = raw['right_eigenvectors']
    assert np.isfinite(v).all() and np.all((mu > 0) & (mu < 1))
    weights = mu / (1 - mu) if t == 0 else mu ** t
    return v[:, 1:4] / v[:, [0]] * weights


def g3_dispersion(raw, t=1):
    """RMS distance to the centroid of the vertices in the first three diffusion coordinates."""
    q = coordinates(raw, t)
    center = q.mean(axis=0)
    return float(np.sqrt(np.sum((q - center) ** 2, axis=1).mean()))


def fit(x, y):
    """Least-squares slope, intercept and R^2."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    xc, yc = x - x.mean(), y - y.mean()
    b = float((xc * yc).sum() / (xc * xc).sum())
    a = float(y.mean() - b * x.mean())
    resid = y - a - b * x
    r2 = float(1 - (resid ** 2).sum() / (yc ** 2).sum())
    return b, a, r2


def network_order(reference_g1, networks):
    """Networks ordered by their mean in the group reference principal gradient (ties broken by NETWORKS order)."""
    return sorted(NETWORKS, key=lambda n: (float(reference_g1[networks == n].mean()), NETWORKS.index(n)))


def network_rank_slope(aligned_g1, networks, order):
    """Slope of the scan's network means of the aligned principal gradient against network rank 1..7."""
    y = np.array([aligned_g1[networks == n].mean() for n in order])
    b, a, r2 = fit(np.arange(1, 8), y)
    return dict(network_rank_slope=b, intercept=a, R2=r2, **{f'G1_{n}': float(v) for n, v in zip(order, y)})
