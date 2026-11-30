"""Uncertainty bands on the headline coverage (share of residents within 400 / 800 m of a mapped stop).
Sources: (1) population-unit disagreement WorldPop vs CAPMAS-2018 TfC hexagons (empirical, distribution-free resampling of hexagon log-ratios);
(2) district cluster bootstrap; (3) stop position error (random jitter 30 / 60 m); (4) alternative population source CAPMAS hex totals."""
import json, sys, numpy as np, pandas as pd, geopandas as gpd
from scipy.spatial import cKDTree
rng = np.random.default_rng(12)
P = pd.read_parquet("data/processed/cells.parquet"); net = json.load(open("data/processed/network.json")); S = net["stops"]
H = gpd.read_file("/Users/khalid/projects/cairo-microbus-feeder/data/raw/tfc/cairo_population__employment_access___hexagons.json")[["id", "pop_18", "geometry"]]
pts = gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.lon, P.lat), crs=4326); j = gpd.sjoin(pts, H[["id", "geometry"]], how="left", predicate="within"); j = j[~j.index.duplicated()]
P["hex"] = j["id"].values
adm = gpd.read_file("data/raw/adm/egy_adm2.geojson")[["shapeName", "geometry"]].dissolve("shapeName", as_index=False); P["dist"] = gpd.sjoin(pts, adm, how="left", predicate="within").shapeName.groupby(level=0).first().reindex(P.index).values
kx = 111.32 * np.cos(np.radians(30.05)) * 1000; ky = 110.57 * 1000; cxy = np.c_[P.lon * kx, P.lat * ky]; sxy = np.array([[s["lon"] * kx, s["lat"] * ky] for s in S])
def cov(sx, r): d = cKDTree(sx).query(cxy)[0]; return d <= r
w = P["pop"].values; out = dict(total_pop=float(w.sum()))
for r in (400, 800):
    c = cov(sxy, r); out[f"point_{r}"] = float(w[c].sum() / w.sum())
    # (2) cluster bootstrap over districts
    groups = P.groupby("dist").indices; names = list(groups); bs = []
    for _ in range(500):
        pick = rng.choice(len(names), len(names)); idx = np.concatenate([groups[names[k]] for k in pick]); bs.append(w[idx][c[idx]].sum() / w[idx].sum())
    out[f"district_bootstrap_ci95_{r}"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    # (3) stop jitter
    jt = []
    for _ in range(40):
        sj = sxy + rng.normal(0, 30 if True else 0, sxy.shape); jt.append(w[cov(sj, r)].sum() / w.sum())
    jt60 = [w[cov(sxy + rng.normal(0, 60, sxy.shape), r)].sum() / w.sum() for _ in range(40)]
    out[f"jitter30_range_{r}"] = [float(min(jt)), float(max(jt))]; out[f"jitter60_range_{r}"] = [float(min(jt60)), float(max(jt60))]
    # (1)+(4) population-unit disagreement
    d = P.assign(c=c, wc=w * c).dropna(subset=["hex"]).groupby("hex").agg(wp=("pop", "sum"), wpc=("wc", "sum")); d = d.join(H.set_index("id").pop_18.rename("cap")); d = d[(d.wp > 50) & (d.cap > 50)]
    out[f"capmas_weighted_{r}"] = float((d.cap * d.wpc / d.wp).sum() / d.cap.sum()); out[f"worldpop_same_hexes_{r}"] = float(d.wpc.sum() / d.wp.sum())
    lr = np.log(d.cap / d.wp); lr = lr - lr.median(); cv = (d.wpc / d.wp).values; wp = d.wp.values; mc = []
    for _ in range(1000):
        e = rng.choice(lr.values, len(wp)); ww = wp * np.exp(e); mc.append((ww * cv).sum() / ww.sum())
    out[f"unit_disagreement_band95_{r}"] = [float(np.percentile(mc, 2.5)), float(np.percentile(mc, 97.5))]
out["hex_log_ratio_cap_over_wp"] = dict(median_offset=float(np.log(d.cap.sum() / d.wp.sum())), mad=float(np.median(np.abs(lr))), n_hex=int(len(d)), corr=float(np.corrcoef(d.cap, d.wp)[0, 1]))
out["note"] = "Band = union of what we could vary: population-unit disagreement (MC over hexagon-level WorldPop/CAPMAS log-ratios), district bootstrap, stop position error. It does NOT include missing stops (2019 survey incompleteness), which is a one-sided bias: true coverage is likely higher than shown."
json.dump(out, open("data/processed/coverage_uncertainty.json", "w"), indent=1); print(json.dumps(out, indent=1))
