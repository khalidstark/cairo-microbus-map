"""Use the shared functional population units (VTG-Pop, /Users/khalid/projects/_shared_data/population) instead of the WorldPop grid:
coverage, desert score, hourly (presence-weighted) coverage, spatial scan, gap-weighted stop siting; report how conclusions change."""
import sys, json, os, numpy as np, pandas as pd, geopandas as gpd
from scipy.spatial import cKDTree
from scipy.stats import spearmanr
sys.path.insert(0, "/Users/khalid/projects/_shared_data/population"); sys.path.insert(0, "src")
import pop_api as pa, spatial_scan as ss
from pyproj import Transformer
READY = os.path.exists("/Users/khalid/projects/_shared_data/population/READY"); rng = np.random.default_rng(5)
U = pa.load_units(); U = U[U.pop_est > 0].reset_index(drop=True)
net = json.load(open("data/processed/network.json")); T = Transformer.from_crs(4326, 32636, always_xy=True)
sx, sy = T.transform([s["lon"] for s in net["stops"]], [s["lat"] for s in net["stops"]]); stree = cKDTree(np.c_[sx, sy])
K = 12; X, R = ss.sample_points(U, K, rng); d = stree.query(X)[0]
tph = np.zeros(len(net["stops"]))
for p in net["patterns"]:
    w = [w for w in p["wins"] if w["s"] <= 28800 < w["e"]][0]
    for s_ in p["stops"][:-1]: tph[s_] += 3600 / w["h"]
tph400 = np.array([tph[i].sum() if len(i) else 0 for i in map(np.array, stree.query_ball_point(X, 400))])
prox = np.clip(1 - d / 800, 0, 1); access = 100 * (0.5 * prox + 0.5 * np.clip(tph400 / 60, 0, 1)); desert = 100 - access
pop_pt = U.pop_est.values[R] / K; lo_pt = U.pop_lo.values[R] / K; hi_pt = U.pop_hi.values[R] / K
out = dict(ready_marker_present=READY, units=int(len(U)), total_pop_units=float(U.pop_est.sum()), total_pop_units_90=[float(U.pop_lo.sum()), float(U.pop_hi.sum())], wp_pop_same_units=float(U.wp_pop.sum()), points_per_unit=K)
# --- WorldPop grid, whole box and restricted to the unit footprint (like for like)
P = pd.read_parquet("data/processed/cells.parquet"); g = gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.lon, P.lat), crs=4326); uid = pa.assign_units(g, 300.0).values
foot = uid >= 0
def sh(w, m): return float(w[m].sum() / w.sum())
out["worldpop_all"] = dict(total=float(P["pop"].sum()), pct_400=100 * sh(P["pop"].values, P.d_nearest_m.values <= 400), pct_800=100 * sh(P["pop"].values, P.d_nearest_m.values <= 800))
out["worldpop_footprint"] = dict(total=float(P["pop"][foot].sum()), pct_400=100 * sh(P["pop"].values[foot], P.d_nearest_m.values[foot] <= 400), pct_800=100 * sh(P["pop"].values[foot], P.d_nearest_m.values[foot] <= 800))
out["units"] = {f"pct_{r}": 100 * sh(pop_pt, d <= r) for r in (400, 800)}
sl = (U.pop_est.values - U.pop_lo.values) / 1.645; sh_ = (U.pop_hi.values - U.pop_est.values) / 1.645; draws = {400: [], 800: []}
for _ in range(200):
    z = rng.standard_normal(len(U)); pu = np.clip(U.pop_est.values + np.where(z < 0, z * sl, z * sh_), 0, None)[R] / K
    for r in (400, 800): draws[r].append(100 * pu[d <= r].sum() / pu.sum())
for r in (400, 800): out["units"][f"pct_{r}_band95_independent_unit_errors"] = [float(np.percentile(draws[r], 2.5)), float(np.percentile(draws[r], 97.5))]
out["units"]["people_no_stop_800"] = float(pop_pt[d > 800].sum()); out["worldpop_all"]["people_no_stop_800"] = float(P["pop"][P.d_nearest_m > 800].sum())
out["units"]["unit_pop_inside_hex_footprint_note"] = "units cover built-up area only; people living in the desert fringe are outside the units"
# --- hourly presence-weighted coverage
H = pa.load_hourly(); pres = H.pivot(index="unit_id", columns="hour", values="presence").reindex(U.unit_id).fillna(0).values
cv = (d <= 400); per = {}
for nm, hrs in pa.PERIODS.items():
    pr = pres[:, hrs].mean(axis=1)[R] / K; per[nm] = dict(people_present=float(pr.sum()), pct_present_within_400=100 * float(pr[cv].sum() / pr.sum()), pct_present_within_800=100 * float(pr[d <= 800].sum() / pr.sum()))
out["presence_weighted_by_period"] = per
# --- district table units vs WorldPop
adm = gpd.read_file("data/raw/adm/egy_adm2.geojson")[["shapeName", "geometry"]].dissolve("shapeName", as_index=False).to_crs(32636)
pts = gpd.GeoDataFrame({"w": pop_pt, "ok400": d <= 400, "ok800": d <= 800, "des": desert * pop_pt}, geometry=gpd.points_from_xy(X[:, 0], X[:, 1]), crs=32636)
dist_u = gpd.sjoin(pts, adm, how="left", predicate="within").groupby("shapeName").agg(pop_b=("w", "sum"), c400=("ok400", lambda s: 0), n=("w", "size"))
jj = gpd.sjoin(pts, adm, how="left", predicate="within"); jj["w4"] = jj.w * jj.ok400; jj["w8"] = jj.w * jj.ok800
du = jj.groupby("shapeName").agg(pop_b=("w", "sum"), w4=("w4", "sum"), w8=("w8", "sum"), des=("des", "sum")); du["pct400_b"] = 100 * du.w4 / du.pop_b; du["pct800_b"] = 100 * du.w8 / du.pop_b; du["desert_b"] = du.des / du.pop_b
Pg = g.to_crs(32636); Pg["w4"] = Pg["pop"] * (Pg.d_nearest_m <= 400); Pg["w8"] = Pg["pop"] * (Pg.d_nearest_m <= 800); Pg["des"] = Pg["pop"] * Pg.desert_score
ja = gpd.sjoin(Pg, adm, how="left", predicate="within").groupby("shapeName").agg(pop_a=("pop", "sum"), w4=("w4", "sum"), w8=("w8", "sum"), des=("des", "sum")); ja["pct400_a"] = 100 * ja.w4 / ja.pop_a; ja["pct800_a"] = 100 * ja.w8 / ja.pop_a; ja["desert_a"] = ja.des / ja.pop_a
D = du.join(ja, rsuffix="_a", how="inner"); D = D[(D.pop_a >= 20000) & (D.pop_b >= 5000)]
rho = float(spearmanr(D.desert_a, D.desert_b)[0]); worst = lambda col: set(D.sort_values(col, ascending=False).head(10).index)
unserved_a = (D.pop_a * (1 - D.pct800_a / 100)); unserved_b = (D.pop_b * (1 - D.pct800_b / 100))
out["districts"] = dict(n=int(len(D)), spearman_desert_score=rho, top10_overlap_desert=len(worst("desert_a") & worst("desert_b")), top10_people_no_stop_overlap=len(set(unserved_a.sort_values(ascending=False).head(10).index) & set(unserved_b.sort_values(ascending=False).head(10).index)),
                        top_unserved_worldpop=list(unserved_a.sort_values(ascending=False).head(6).round(0).items()), top_unserved_units=list(unserved_b.sort_values(ascending=False).head(6).round(0).items()))
dj = [dict(name=n, pop_a=float(r.pop_a), pop_b=float(r.pop_b), pct800_a=float(r.pct800_a), pct800_b=float(r.pct800_b)) for n, r in D.sort_values("pop_a", ascending=False).head(25).iterrows()]
web = dict(sources=[dict(name="WorldPop 2020 grid (500 m cells), study box", total_pop=out["worldpop_all"]["total"], pct_400=out["worldpop_all"]["pct_400"], pct_800=out["worldpop_all"]["pct_800"], n_units=int(len(P))),
                    dict(name="WorldPop, inside unit footprint only", total_pop=out["worldpop_footprint"]["total"], pct_400=out["worldpop_footprint"]["pct_400"], pct_800=out["worldpop_footprint"]["pct_800"], n_units=int(foot.sum())),
                    dict(name="Functional units (VTG-Pop, CAPMAS-2018 controlled)", total_pop=out["total_pop_units"], pct_400=out["units"]["pct_400"], pct_800=out["units"]["pct_800"], n_units=int(len(U)))], districts=dj, presence=per,
           note="Units cover built-up land only; coverage is computed from 12 uniformly sampled points per unit with the unit population split evenly (region-to-point sampling, RES_050). Intervals: 90% unit-population intervals from the shared product.")
json.dump(web, open("web/data/popunits_compare.json", "w"))
# --- spatial scan on units (centres on a 1,200-unit random subset for tractability)
uns = np.zeros(len(U)); base = np.zeros(len(U)); np.add.at(uns, R, pop_pt * (d > 800)); np.add.at(base, R, pop_pt)
U2 = U.copy(); sc = ss.scan(U2, base, uns, k=6, reps=199, centers=rng.choice(len(U2), 1200, replace=False), radii_km=(0.75, 1.5, 2.5, 4, 6, 9, 13))
c = sc["clusters"]; out["scan_units"] = dict(n_windows=sc["n_windows"], clusters=c.drop(columns="regions").round(3).to_dict("records"), n_significant_perm=int((c.p_perm <= 0.05).sum()))
sj = json.load(open("data/processed/scan_hex_worldpop.json"))["sampled20"]["clusters"]; out["scan_worldpop_hex"] = dict(n_significant_perm=int(sum(x["p_perm"] <= 0.05 for x in sj)))
json.dump(out, open("data/processed/popunits_compare.json", "w"), indent=1, default=float)
c.to_pickle("data/raw/scan_units_clusters.pkl")
cells = pd.DataFrame(dict(lon=T.transform(X[:, 0], X[:, 1], direction="INVERSE")[0], lat=T.transform(X[:, 0], X[:, 1], direction="INVERSE")[1], pop=pop_pt, n_stops_400=stree.query_ball_point(X, 400, return_length=True)))
cells.to_parquet("data/raw/unit_points.parquet"); print(json.dumps({k: v for k, v in out.items() if k not in ("scan_units",)}, indent=1, default=float)); print(c[["radius_km", "rel_risk", "pop", "share", "p_perm"]].round(3).to_string())
