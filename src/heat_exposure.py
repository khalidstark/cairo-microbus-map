"""Heat exposure of access walks, stops and districts, joined to the transit-gap and coverage results.

Reads (read-only) the shared heat product /Users/khalid/projects/_shared_data/heat (Landsat 8/9 summer daytime
SURFACE temperature, about 10:30 local; NOT air or felt temperature) and the street walk graph of the sibling
last-mile project (lon 31.0-31.9 only). Writes data/processed/heat_exposure.json, web/data/heat.json,
web/data/heat_districts.geojson and web/data/heat_lst.png.

Method
  1. One multi-source Dijkstra from all mapped stops over the pedestrian graph gives, for every street node, the
     nearest stop by street and the walk to it. LST (30 m median composite) and modelled 15:00 shade are sampled at
     every node and integrated along that walk (same quantities as heat_api.route_exposure; parity is checked).
  2. Residents = WorldPop people in the 100 m heat cells, snapped to the nearest street node (<= 150 m).
     "Access walk" = walk to the nearest stop when it is <= 800 m by street, at 1.25 m/s (the router's speed).
  3. Stops are merged into physical clusters (150 m, complete linkage) and ranked for shade.
  4. District aggregates are correlated (Spearman, bootstrap over districts) with coverage and the transit-vs-car gap.
Run: .venv/bin/python src/heat_exposure.py
"""
import json, sys, numpy as np, pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.stats import spearmanr, rankdata
from pyproj import Transformer
from shapely.geometry import LineString

HEAT = "/Users/khalid/projects/_shared_data/heat"
WALK = "/Users/khalid/projects/cairo-lastmile-micromobility/data/processed/"
sys.path.insert(0, HEAT)
import heat_api as H  # noqa: E402

SPEED = 1.25           # m/s, same as the router and the gap analysis
LIMIT = 800.0          # m by street: an "access walk"
SNAP_MAX = 150.0       # m, resident cell or stop to street node
REF_C = 35.0           # reference for degree-minutes (heat product convention)
RNG = np.random.default_rng(7)
T = Transformer.from_crs(4326, 32636, always_xy=True)
TI = Transformer.from_crs(32636, 4326, always_xy=True)


def wmean(v, w):
    ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
    return float(np.sum(v[ok] * w[ok]) / np.sum(w[ok])) if ok.any() else float("nan")


def wquant(v, w, q):
    ok = np.isfinite(v) & (w > 0); v, w = v[ok], w[ok]; o = np.argsort(v); c = np.cumsum(w[o]) / w.sum()
    return float(v[o][np.searchsorted(c, q)])


def boot_rho(x, y, n=5000):
    """Spearman rho with a percentile bootstrap 95% interval over units and a permutation p-value."""
    x, y = np.asarray(x, float), np.asarray(y, float); ok = np.isfinite(x) & np.isfinite(y); x, y = x[ok], y[ok]; m = len(x)
    if m < 8: return dict(n=int(m), rho=None, lo=None, hi=None, p=None)
    r = spearmanr(x, y)[0]; bs = []
    for _ in range(n):
        i = RNG.integers(0, m, m)
        if len(np.unique(x[i])) > 2 and len(np.unique(y[i])) > 2: bs.append(spearmanr(x[i], y[i])[0])
    rx, ry = rankdata(x), rankdata(y)
    perm = np.array([np.corrcoef(rx, RNG.permutation(ry))[0, 1] for _ in range(n)])
    return dict(n=int(m), rho=round(float(r), 2), lo=round(float(np.percentile(bs, 2.5)), 2), hi=round(float(np.percentile(bs, 97.5)), 2),
                p=round(float((np.sum(np.abs(perm) >= abs(r)) + 1) / (n + 1)), 4))


# ---------------------------------------------------------------- network: stops, routes, frequency
net = json.load(open("web/data/network.json"))
ST = pd.DataFrame(net["stops"]); nS = len(ST)
routes = [set() for _ in range(nS)]; tph = np.zeros(nS)
for p in net["patterns"]:
    w = next((w for w in p["wins"] if w["s"] <= 46800 < w["e"]), None) or p["wins"][0]
    for s in set(p["stops"]):
        routes[s].add(p["route"]); tph[s] += 3600.0 / max(w["h"], 60)
ST["routes"] = [len(r) for r in routes]; ST["tph"] = tph
sx, sy = T.transform(ST.lon.values, ST.lat.values); ST["x"], ST["y"] = sx, sy
Z = linkage(np.c_[sx, sy], "complete"); ST["cl"] = fcluster(Z, 150.0, "distance") - 1
nC = ST.cl.max() + 1

# ---------------------------------------------------------------- walk graph + heat at nodes
nd = pd.read_parquet(WALK + "walk_nodes.parquet"); ed = pd.read_parquet(WALK + "walk_edges.parquet")
idx = pd.Series(np.arange(len(nd)), index=nd.osmid.values)
u = idx.reindex(ed.u.values).values; v = idx.reindex(ed.v.values).values; ok = ~(np.isnan(u) | np.isnan(v))
u, v, ln = u[ok].astype(int), v[ok].astype(int), ed.length.values[ok].astype(float)
N = len(nd); A = sparse.coo_matrix((np.r_[ln, ln], (np.r_[u, v], np.r_[v, u])), shape=(N, N)).tocsr()
nx, ny = T.transform(nd.x.values, nd.y.values); tree = cKDTree(np.c_[nx, ny])
EXT = (float(nd.x.min()), float(nd.x.max()), float(nd.y.min()), float(nd.y.max()))
lst_n = H._sample("lst_summer_day_p50_30m.tif", nx, ny).astype("float64")
cells, gx0, key = H._cells()
ci = ((cells.x.values - gx0) // 100).astype(np.int64); cj = (cells.y.values // 100).astype(np.int64)
ck = pd.Series(np.arange(len(cells)), index=ci * 100000 + cj)


def cell_of(x, y):
    k = ((np.asarray(x) - gx0) // 100).astype(np.int64) * 100000 + (np.asarray(y) // 100).astype(np.int64)
    return ck.reindex(k).values


def cellcol(col, x, y):
    k = cell_of(x, y); out = np.full(len(k), np.nan); m = ~np.isnan(k); out[m] = cells[col].values[k[m].astype(int)]; return out


shade_n = cellcol("shade_total_15h", nx, ny)

sd, sn = tree.query(np.c_[sx, sy]); ST["snap_m"] = sd; ST["in_walk"] = sd <= SNAP_MAX
src_nodes = np.unique(sn[ST.in_walk.values])
dist, pred, source = dijkstra(A, directed=False, indices=src_nodes, min_only=True, return_predecessors=True, limit=1500.0)
node_stop = pd.Series(np.nonzero(ST.in_walk.values)[0], index=sn[ST.in_walk.values]).groupby(level=0).first()
reach = np.nonzero(np.isfinite(dist))[0]; order = reach[np.argsort(dist[reach])]
cLT = np.zeros(N); cCov = np.zeros(N); c45 = np.zeros(N); c50 = np.zeros(N); cEx = np.zeros(N); cSun = np.zeros(N); cShCov = np.zeros(N)
lv, sv = lst_n, shade_n
for n in order:                                           # predecessors are always closer, so already done
    q = pred[n]
    if q < 0: continue
    L = dist[n] - dist[q]; a, b = lv[n], lv[q]
    fa, fb = a == a, b == b
    if fa or fb:
        m = (a + b) / 2 if fa and fb else (a if fa else b)
        cLT[n] = cLT[q] + L * m; cCov[n] = cCov[q] + L
        h45 = ((a > 45) + (b > 45)) / 2 if fa and fb else float(m > 45); h50 = ((a > 50) + (b > 50)) / 2 if fa and fb else float(m > 50)
        c45[n] = c45[q] + L * h45; c50[n] = c50[q] + L * h50; cEx[n] = cEx[q] + L * max(m - REF_C, 0.0)
    else:
        cLT[n], cCov[n], c45[n], c50[n], cEx[n] = cLT[q], cCov[q], c45[q], c50[q], cEx[q]
    sa, sb = sv[n], sv[q]
    if sa == sa or sb == sb:
        sm = (sa + sb) / 2 if (sa == sa and sb == sb) else (sa if sa == sa else sb)
        cSun[n] = cSun[q] + L * (1 - sm); cShCov[n] = cShCov[q] + L
    else:
        cSun[n], cShCov[n] = cSun[q], cShCov[q]

# ---------------------------------------------------------------- parity with heat_api.route_exposure
par = []
cand = order[(dist[order] > 250) & (dist[order] <= LIMIT)]
for n in RNG.choice(cand, 300, replace=False):
    path = [n]
    while pred[path[-1]] >= 0: path.append(pred[path[-1]])
    r = H.route_exposure(LineString(np.c_[nx[path], ny[path]]), speed_ms=SPEED)
    if cCov[n] > 0 and np.isfinite(r["lst_p50_mean"]):
        par.append((cLT[n] / cCov[n] - r["lst_p50_mean"], cEx[n] / SPEED / 60 - r["exposure_index"], r["exposure_index"]))
par = np.array(par)
PARITY = dict(n=int(len(par)), lst_mean_abs_diff_c=round(float(np.median(np.abs(par[:, 0]))), 3), lst_p95_abs_diff_c=round(float(np.percentile(np.abs(par[:, 0]), 95)), 2),
              exposure_index_median_rel_diff=round(float(np.median(np.abs(par[:, 1]) / np.maximum(par[:, 2], 1e-9))), 3))
print("parity vs heat_api.route_exposure", PARITY)

# ---------------------------------------------------------------- residents and their access walks
R = cells[(cells["pop"] > 0)].copy()
lon, lat = TI.transform(R.x.values, R.y.values); R["lon"], R["lat"] = lon, lat
R = R[(R.lon >= 30.90) & (R.lon <= 31.73) & (R.lat >= 29.75) & (R.lat <= 30.30)].copy()      # the project's study box
R["in_ext"] = (R.lon >= EXT[0]) & (R.lon <= EXT[1]) & (R.lat >= EXT[2]) & (R.lat <= EXT[3])
dn, nn = tree.query(np.c_[R.x.values, R.y.values]); R["snap"] = dn; R["node"] = nn
W = R[R.in_ext & (R.snap <= SNAP_MAX)].copy()
n_ = W.node.values; d_ = dist[n_] + W.snap.values
W["walk_m"] = d_; W["served"] = np.isfinite(d_) & (d_ <= LIMIT)
cov = cCov[n_] + W.snap.values                              # snap leg takes the resident cell's own temperature
lt = cLT[n_] + W.snap.values * W.lst_p50.values
W["walk_lst"] = lt / cov
W["walk_min"] = d_ / SPEED / 60
W["min45"] = (c45[n_] + W.snap.values * (W.lst_p50.values > 45)) / SPEED / 60
W["min50"] = (c50[n_] + W.snap.values * (W.lst_p50.values > 50)) / SPEED / 60
W["dose"] = (cEx[n_] + W.snap.values * np.clip(W.lst_p50.values - REF_C, 0, None)) / SPEED / 60        # degC-minutes above 35 C
shc = cShCov[n_]; W["sun_frac"] = np.where(shc > 0, cSun[n_] / np.where(shc > 0, shc, 1), np.nan)
src = source[n_]; W["stop"] = np.where(src >= 0, node_stop.reindex(src).values, np.nan)
SV = W[W.served].copy(); SV["cl"] = ST.cl.values[SV["stop"].astype(int).values]
pw = SV["pop"].values


def share_hot(shift, thr):
    """Share of access-walk time on surfaces above thr if every LST value were `shift` degrees different (systematic error)."""
    key_ = (shift, thr)
    a = np.zeros(N); lvs = lv + shift
    for n in order:
        q = pred[n]
        if q < 0: continue
        L = dist[n] - dist[q]; x1, x2 = lvs[n], lvs[q]
        f1, f2 = x1 == x1, x2 == x2
        a[n] = a[q] + (L * (((x1 > thr) + (x2 > thr)) / 2 if f1 and f2 else float((x1 if f1 else x2) > thr)) if (f1 or f2) else 0.0)
    hot = (a[SV.node.values] + SV.snap.values * ((SV.lst_p50.values + shift) > thr)) / SPEED / 60
    return float(np.sum(hot * pw) / np.sum(SV.walk_min.values * pw))


s45 = float(np.sum(SV.min45 * pw) / np.sum(SV.walk_min * pw)); s50 = float(np.sum(SV.min50 * pw) / np.sum(SV.walk_min * pw))
s45_band = sorted([share_hot(-2.0, 45), share_hot(2.0, 45)]); s50_band = sorted([share_hot(-2.0, 50), share_hot(2.0, 50)])
pop_box = float(R["pop"].sum()); pop_ext = float(W["pop"].sum()); pop_srv = float(pw.sum())
SUMMARY = dict(
    pop_study_box=round(pop_box), pop_in_walk_network=round(pop_ext), pop_with_access_walk=round(pop_srv),
    share_with_stop_800m_street=round(pop_srv / pop_ext, 3),
    walk_min_median=round(wquant(SV.walk_min.values, pw, .5), 1), walk_min_p90=round(wquant(SV.walk_min.values, pw, .9), 1),
    walk_lst_mean_c=round(wmean(SV.walk_lst.values, pw), 1), walk_lst_p10_c=round(wquant(SV.walk_lst.values, pw, .1), 1), walk_lst_p90_c=round(wquant(SV.walk_lst.values, pw, .9), 1),
    lst_unc_c=round(wmean(SV.lst_unc_c.values, pw), 1),
    share_walk_time_above_45c=round(s45, 3), share_above_45c_if_lst_pm2c=[round(x, 3) for x in s45_band],
    share_walk_time_above_50c=round(s50, 3), share_above_50c_if_lst_pm2c=[round(x, 3) for x in s50_band],
    dose_median_degmin=round(wquant(SV.dose.values, pw, .5), 1),
    shade_15h_mean=round(1 - wmean(SV.sun_frac.values, pw), 3),
    home_lst_served_c=round(wmean(SV.lst_p50.values, pw), 2), home_lst_unserved_c=round(wmean(W[~W.served].lst_p50.values, W[~W.served]["pop"].values), 2),
    city_cells_lst_median_c=round(float(cells.lst_p50.median()), 1), ref_c=REF_C, speed_ms=SPEED, limit_m=LIMIT)
print(json.dumps(SUMMARY, indent=1))

# ---------------------------------------------------------------- stops: clusters ranked for shade
ST["lst_stop"] = H._sample("lst_summer_day_p50_30m.tif", sx, sy)
for c in ["shade_total_15h", "shade_unc_15h", "lst_unc_c", "tree_frac", "lst_p50"]: ST[c] = cellcol(c, sx, sy)
ST["lst_stop"] = ST.lst_stop.fillna(ST.lst_p50)
g = ST.groupby("cl")
CL = pd.DataFrame(dict(lat=g.lat.mean(), lon=g.lon.mean(), n_stops=g.size(), tph=g.tph.sum(), lst=g.lst_stop.mean(), shade=g.shade_total_15h.mean(),
                       shade_unc=g.shade_unc_15h.mean(), lst_unc=g.lst_unc_c.mean(), in_walk=g.in_walk.any()))
CL["name"] = g.apply(lambda d: d.sort_values("tph", ascending=False).n.iloc[0])
CL["routes"] = [len(set().union(*[routes[i] for i in ix])) for ix in g.indices.values()]
a = SV.groupby("cl")
CL["pop"] = a["pop"].sum().reindex(CL.index).fillna(0)
CL["walk_lst"] = a.apply(lambda d: wmean(d.walk_lst.values, d["pop"].values)).reindex(CL.index)
CL["walk_min"] = a.apply(lambda d: wmean(d.walk_min.values, d["pop"].values)).reindex(CL.index)
CL["dose"] = a.apply(lambda d: wmean(d.dose.values, d["pop"].values)).reindex(CL.index)
CL = CL[np.isfinite(CL.lst)].copy(); CL["shade"] = CL.shade.fillna(0); CL["shade_unc"] = CL.shade_unc.fillna(0)
pr = lambda s: rankdata(s, method="average") / len(s)


def score(lst, shade):
    hazard = (pr(lst) + pr(1 - shade)) / 2                 # hot surface, little modelled shade
    busy = (pr(CL.tph.values) + pr(CL.routes.values) + pr(CL["pop"].values)) / 3   # schedule and catchment proxies; no ridership counts exist
    return 100 * hazard * busy


CL["heat_score"] = score(CL.lst.values, CL.shade.values)
CL["busy"] = (pr(CL.tph.values) + pr(CL.routes.values) + pr(CL["pop"].values)) / 3
CL["rank"] = rankdata(-CL.heat_score.values, method="min").astype(int)
K, M = 25, 400
ranks = np.empty((M, len(CL)))
for m in range(M):       # per-cluster LST noise (the systematic 2 C part shifts every stop alike and cannot change the order) + shade height bias
    l2 = CL.lst.values + RNG.normal(0, 1.0, len(CL)); s2 = np.clip(CL.shade.values + RNG.uniform(0, 1) * CL.shade_unc.values + RNG.normal(0, .03, len(CL)), 0, 1)
    ranks[m] = rankdata(-score(l2, s2), method="min")
CL["p_top"] = (ranks <= K).mean(0); CL["rank_lo"] = np.percentile(ranks, 5, 0).astype(int); CL["rank_hi"] = np.percentile(ranks, 95, 0).astype(int)
top = CL.sort_values("heat_score", ascending=False)
print(top.head(15)[["name", "routes", "tph", "pop", "lst", "shade", "heat_score", "p_top", "rank_lo", "rank_hi"]].to_string())
busyQ = CL[CL.busy >= CL.busy.quantile(.75)]
STOPS_FACTS = dict(n_clusters=int(len(CL)), n_stops=int(nS), stops_outside_walk_network=int((~ST.in_walk).sum()),
                   lst_at_stops_median_c=round(float(CL.lst.median()), 1), lst_at_stops_p10_c=round(float(CL.lst.quantile(.1)), 1), lst_at_stops_p90_c=round(float(CL.lst.quantile(.9)), 1),
                   share_clusters_no_modelled_shade=round(float((CL.shade < .05).mean()), 3), shade_median=round(float(CL.shade.median()), 3),
                   busy_quartile_lst_median_c=round(float(busyQ.lst.median()), 1), busy_quartile_shade_median=round(float(busyQ.shade.median()), 3),
                   top_k=K, top_k_stable=int((top.head(K).p_top >= .8).sum()),
                   rho_busy_vs_lst=boot_rho(CL.busy.values, CL.lst.values, 2000))
print(STOPS_FACTS)

# ---------------------------------------------------------------- districts: heat next to coverage and the car gap
D = pd.read_csv("data/processed/districts.csv").rename(columns={"district": "name"})
gd = json.load(open("web/data/gap_districts.geojson"))
G = pd.DataFrame([f["properties"] for f in gd["features"]])[["name", "n", "gap_min", "unreach", "walk_min"]].rename(columns={"walk_min": "gap_walk_min", "n": "gap_n"})
rows = []
for name, d in W.groupby("district"):
    s = d[d.served]; allr = R[R.district == name]
    rows.append(dict(name=name, pop_heat=float(allr["pop"].sum()), pop_walknet=float(d["pop"].sum()), share_in_walknet=float(d["pop"].sum() / max(allr["pop"].sum(), 1)),
                     home_lst=wmean(allr.lst_p50.values, allr["pop"].values), served_share=float(s["pop"].sum() / d["pop"].sum()),
                     walk_lst=wmean(s.walk_lst.values, s["pop"].values) if len(s) else np.nan, walk_min=wmean(s.walk_min.values, s["pop"].values) if len(s) else np.nan,
                     dose=wmean(s.dose.values, s["pop"].values) if len(s) else np.nan, sun_frac=wmean(s.sun_frac.values, s["pop"].values) if len(s) else np.nan,
                     hot45=float(np.sum(s.min45 * s["pop"]) / np.sum(s.walk_min * s["pop"])) if len(s) else np.nan, pop_served=float(s["pop"].sum()),
                     tree=wmean(allr.tree_frac.values, allr["pop"].values), crop=wmean(allr.crop_frac.values, allr["pop"].values), bare=wmean(allr.bare_frac.values, allr["pop"].values)))
DH = pd.DataFrame(rows).merge(D, on="name", how="left").merge(G, on="name", how="left")
DH.loc[DH.pop_served < 5000, ["walk_lst", "walk_min", "dose", "sun_frac", "hot45"]] = np.nan       # too few served residents for a walk statistic
DH.loc[DH.gap_n < 25, ["gap_min", "unreach"]] = np.nan
B = DH[(DH.pop_heat >= 20000) & (DH.share_in_walknet >= .8) & DH["pop"].notna()].copy()
CORR = dict(
    home_lst_vs_no_stop_800=dict(x="share of residents with no stop within 800 m (straight line, districts.csv)", y="population-weighted surface temperature where residents live", **boot_rho(100 - B.pct_800m, B.home_lst)),
    home_lst_vs_desert_score=dict(x="transit-desert score", y="surface temperature where residents live", **boot_rho(B.desert_score, B.home_lst)),
    walk_lst_vs_no_stop_800=dict(x="share of residents with no stop within 800 m", y="mean surface temperature along access walks (served residents)", **boot_rho(100 - B.pct_800m, B.walk_lst)),
    walk_lst_vs_gap=dict(x="median transit-minus-car gap, minutes (districts with >= 25 survey trips)", y="mean surface temperature along access walks", **boot_rho(B.gap_min, B.walk_lst)),
    home_lst_vs_gap=dict(x="median transit-minus-car gap", y="surface temperature where residents live", **boot_rho(B.gap_min, B.home_lst)),
    home_lst_vs_unreach=dict(x="share of survey trips with no transit path", y="surface temperature where residents live", **boot_rho(B.unreach, B.home_lst)),
    dose_vs_gap=dict(x="median transit-minus-car gap", y="degree-minutes above 35 C on the access walk (longer walks raise it mechanically)", **boot_rho(B.gap_min, B.dose)),
    walk_min_vs_gap=dict(x="median transit-minus-car gap", y="access-walk minutes (served residents)", **boot_rho(B.gap_min, B.walk_min)),
    crop_vs_no_stop_800=dict(x="share of residents with no stop within 800 m", y="cropland fraction where residents live", **boot_rho(100 - B.pct_800m, B.crop)))
for k, c in CORR.items(): print(k, c["n"], c["rho"], c["lo"], c["hi"], c["p"])
worst = B.sort_values("pct_800m").head(10); rest = B.drop(worst.index)
gapw = B[B.gap_min.notna()].sort_values("gap_min", ascending=False).head(10); gapr = B[B.gap_min.notna()].drop(gapw.index)


def diff_ci(a, b, n=5000):
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    bs = [RNG.choice(a, len(a)).mean() - RNG.choice(b, len(b)).mean() for _ in range(n)]
    return dict(diff=round(float(a.mean() - b.mean()), 2), lo=round(float(np.percentile(bs, 2.5)), 2), hi=round(float(np.percentile(bs, 97.5)), 2), n_a=int(len(a)), n_b=int(len(b)))


CONTRAST = dict(home_lst_worst10_coverage_minus_rest=diff_ci(worst.home_lst.values, rest.home_lst.values),
                walk_lst_worst10_gap_minus_rest=diff_ci(gapw.walk_lst.values, gapr.walk_lst.values),
                home_lst_worst10_gap_minus_rest=diff_ci(gapw.home_lst.values, gapr.home_lst.values))
print(CONTRAST)
print(B.sort_values("home_lst", ascending=False)[["name", "pop_heat", "home_lst", "walk_lst", "walk_min", "pct_800m", "gap_min", "crop", "bare"]].round(2).to_string())

# ---------------------------------------------------------------- overlay raster (PNG in web mercator) and exports
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from PIL import Image
with rasterio.open(HEAT + "/lst_summer_day_p50_30m.tif") as s:
    tr, w, h = calculate_default_transform(s.crs, "EPSG:3857", s.width, s.height, *s.bounds, resolution=90)
    dst = np.full((h, w), np.nan, "float32")
    reproject(s.read(1), dst, src_transform=s.transform, src_crs=s.crs, dst_transform=tr, dst_crs="EPSG:3857", resampling=Resampling.average, src_nodata=np.nan, dst_nodata=np.nan)
RAMP = [(34, "#2c7fb8"), (38, "#7fcdbb"), (42, "#ffffcc"), (46, "#fecc5c"), (49, "#fd8d3c"), (52, "#e31a1c"), (56, "#800026")]
tt = np.array([t for t, _ in RAMP], float); cc = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for _, c in RAMP], float)
rgba = np.zeros((h, w, 4), "uint8"); okm = np.isfinite(dst)
for k in range(3): rgba[..., k] = np.interp(np.nan_to_num(dst, nan=tt[0]), tt, cc[:, k]).astype("uint8")
rgba[..., 3] = np.where(okm, 255, 0)
Image.fromarray(rgba, "RGBA").quantize(colors=128, method=Image.Quantize.FASTOCTREE).save("web/data/heat_lst.png", optimize=True)
tm = Transformer.from_crs(3857, 4326, always_xy=True)
x0, y1 = tr.c, tr.f; x1, y0 = x0 + tr.a * w, y1 + tr.e * h
(w_, n_lat), (e_, s_lat) = tm.transform(x0, y1), tm.transform(x1, y0)
OVERLAY = dict(url="data/heat_lst.png", coordinates=[[w_, n_lat], [e_, n_lat], [e_, s_lat], [w_, s_lat]], ramp=RAMP, px_m=90,
               p2=round(float(np.nanpercentile(dst, 2)), 1), p50=round(float(np.nanmedian(dst)), 1), p98=round(float(np.nanpercentile(dst, 98)), 1))

r1 = lambda x, d=1: None if x is None or not np.isfinite(x) else round(float(x), d)
stops_out = [dict(id=int(i), name=r["name"], lat=round(r.lat, 5), lon=round(r.lon, 5), heat_score=r1(r.heat_score), rank=int(r["rank"]), lst=r1(r.lst), shade=r1(r.shade, 2),
                  routes=int(r.routes), tph=r1(r.tph, 0), pop=int(round(r["pop"])), walk_lst=r1(r.walk_lst), walk_heat_min=r1(r.walk_min), dose=r1(r.dose, 0),
                  p_top=r1(r.p_top, 2), rank_lo=int(r.rank_lo), rank_hi=int(r.rank_hi)) for i, r in top.iterrows()]
dist_out = [dict(name=r["name"], pop=int(round(r.pop_heat)), home_lst=r1(r.home_lst), walk_lst=r1(r.walk_lst), walk_min=r1(r.walk_min), dose=r1(r.dose, 0), hot45=r1(r.hot45, 2),
                 shade=r1(1 - r.sun_frac, 2) if np.isfinite(r.sun_frac) else None, pct_800m=r1(r.pct_800m), pct_400m=r1(r.pct_400m), desert_score=r1(r.desert_score),
                 gap_min=r1(r.gap_min), unreach=r1(r.unreach, 2), crop=r1(r.crop, 2), bare=r1(r.bare, 2), in_corr=bool(i in B.index)) for i, r in DH.iterrows() if np.isfinite(r.home_lst)]
NOTE = ("Landsat 8/9 summer daytime SURFACE temperature (median of cloud-free scenes, Jun-Sep 2021-2025, about 10:30 local), stated accuracy about 2 C. "
        "It is not air temperature and not felt temperature; mid-afternoon surfaces are hotter. Shade is modelled from building footprints with heights biased low, plus tree cover. "
        "Walks follow the street graph (lon 31.0-31.9 only) to the nearest mapped stop; 'busy' is a schedule and catchment proxy because no ridership counts exist.")
out = dict(source="cairo-heat-walk shared product (Landsat 8/9 C2 L2 ST, 179 scenes)", note=NOTE, summary=SUMMARY, parity=PARITY, stops_facts=STOPS_FACTS, corr=CORR, contrast=CONTRAST,
           reroute=dict(mean_reduction=0.013, median_reduction=0.001, p90_reduction=0.04, n=245, source="cairo-heat-walk docs/PITCH.md: fastest vs coolest walking route, 245 feeder walks, <= 25% detour"),
           overlay=OVERLAY, districts=dist_out, stops=stops_out)
json.dump(out, open("data/processed/heat_exposure.json", "w"), indent=1)
web = dict(out); web["stops"] = stops_out
json.dump(web, open("web/data/heat.json", "w"), separators=(",", ":"))
import geopandas as gpd
from shapely import set_precision
adm = gpd.read_file("data/raw/adm/egy_adm2.geojson")[["shapeName", "geometry"]].dissolve("shapeName", as_index=False).set_index("shapeName")
feats = []
for d in dist_out:
    if d["name"] in adm.index:
        feats.append(dict(type="Feature", properties={k: d[k] for k in ("name", "pop", "home_lst", "walk_lst", "walk_min", "hot45", "pct_800m", "gap_min", "in_corr")},
                          geometry=set_precision(adm.loc[d["name"]].geometry.simplify(0.003), 1e-4).__geo_interface__))
json.dump(dict(type="FeatureCollection", features=feats), open("web/data/heat_districts.geojson", "w"), separators=(",", ":"))
print("wrote", len(stops_out), "stop clusters,", len(dist_out), "districts; overlay", w, "x", h)
