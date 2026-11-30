"""Region-aggregated Kulldorff Poisson scan (RES_050 idea: replace each region by k uniformly sampled points, split counts evenly).
Clusters of HIGH share of residents without a mapped stop within 800 m. Two nulls: (a) Poisson/multinomial on population,
(b) rate permutation (keeps over-dispersion; destroys spatial structure) = the honest one. Usage: import scan()"""
import numpy as np, pandas as pd, geopandas as gpd
from scipy import sparse
from scipy.spatial import cKDTree
def sample_points(gdf_utm, k, rng):
    X, R = [], []
    for i, g in enumerate(gdf_utm.geometry.values):
        minx, miny, maxx, maxy = g.bounds; pts = []
        tries = 0
        while len(pts) < k and tries < 50 * k:
            tries += 1; p = (rng.uniform(minx, maxx), rng.uniform(miny, maxy))
            from shapely.geometry import Point
            if g.contains(Point(p)): pts.append(p)
        if not pts: c = g.representative_point(); pts = [(c.x, c.y)]
        pts = (pts * k)[:k] if len(pts) < k else pts
        X += pts; R += [i] * k
    return np.array(X), np.array(R)
def llr(m, b, M, B):
    """Poisson LLR for high-rate windows (m measured, b baseline inside); arrays."""
    m = np.asarray(m, float); b = np.asarray(b, float); out = np.zeros_like(m)
    ok = (m / np.maximum(b, 1e-9) > (M - m) / np.maximum(B - b, 1e-9)) & (m > 0) & (b < B)
    mm, bb = m[ok], b[ok]
    out[ok] = mm * np.log(mm / bb) + (M - mm) * np.log(np.maximum(M - mm, 1e-9) / (B - bb)) - M * np.log(M / B)
    return out
def scan(gdf, base, meas, k=20, radii_km=(0.75, 1.5, 2.5, 4, 6, 9, 13), reps=499, max_frac=0.25, seed=1, centroid=False, centers=None):
    """gdf: polygons (any crs); base/meas: per-region arrays. Returns dict(clusters=DataFrame, null_max, ...)."""
    rng = np.random.default_rng(seed); g = gdf.to_crs(32636).reset_index(drop=True); n = len(g)
    base = np.asarray(base, float); meas = np.asarray(meas, float); B, M = base.sum(), meas.sum()
    if centroid:
        c = g.geometry.centroid; X = np.c_[c.x, c.y]; R = np.arange(n); k = 1
    else: X, R = sample_points(g, k, rng)
    kk = 1 if centroid else k
    b_pt = base[R] / kk; m_pt = meas[R] / kk
    tree = cKDTree(X); cen = np.c_[g.geometry.centroid.x, g.geometry.centroid.y]
    rows, cols, wins = [], [], []
    for ci in (range(n) if centers is None else centers):
        for r in radii_km:
            idx = tree.query_ball_point(cen[ci], r * 1000)
            if not idx: continue
            if b_pt[idx].sum() > max_frac * B: continue
            w = len(wins); wins.append((ci, r)); rows += [w] * len(idx); cols += idx
    W = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(wins), len(X)))
    b_w = W @ b_pt; m_w = W @ m_pt; L = llr(m_w, b_w, M, B)
    def maxnull(mreg_mat):
        mp = (mreg_mat / kk)[R]  # points x reps
        out = []
        mw = W @ mp
        for j in range(mw.shape[1]): out.append(llr(mw[:, j], b_w, M, B).max())
        return np.array(out)
    # null (a): multinomial on population
    Ma = rng.multinomial(int(round(M)), base / B, size=reps).T.astype(float)
    # null (b): rate permutation
    rate = meas / np.maximum(base, 1e-9); Mb = np.zeros((n, reps))
    for j in range(reps):
        Mb[:, j] = rate[rng.permutation(n)] * base
        Mb[:, j] *= M / Mb[:, j].sum()
    nullA, nullB = maxnull(Ma), maxnull(Mb)
    # extract disjoint clusters in decreasing LLR
    order = np.argsort(-L); taken = np.zeros(len(X), bool); cl = []
    for w in order:
        if L[w] <= 0 or len(cl) >= 12: break
        pts = W[w].indices
        if taken[pts].any(): continue
        taken[pts] = True; reg = np.unique(R[pts])
        pa = (1 + (nullA >= L[w]).sum()) / (reps + 1); pb = (1 + (nullB >= L[w]).sum()) / (reps + 1)
        rr = (m_w[w] / b_w[w]) / ((M - m_w[w]) / (B - b_w[w]))
        cl.append(dict(cx=cen[wins[w][0]][0], cy=cen[wins[w][0]][1], radius_km=wins[w][1], llr=L[w], rel_risk=rr, pop=b_w[w], unserved=m_w[w], share=m_w[w] / b_w[w], p_poisson=pa, p_perm=pb, regions=reg.tolist()))
    return dict(clusters=pd.DataFrame(cl), nullA=nullA, nullB=nullB, n_regions=n, n_windows=len(wins), M=M, B=B)
