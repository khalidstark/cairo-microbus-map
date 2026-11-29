import sys, json, numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, "src"); import spatial_scan as ss
H = gpd.read_file("/Users/khalid/projects/cairo-microbus-feeder/data/raw/tfc/cairo_population__employment_access___hexagons.json")[["id", "pop_18", "geometry"]]
P = pd.read_parquet("data/processed/cells.parquet")
pts = gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.lon, P.lat), crs=4326)
j = gpd.sjoin(pts, H, how="inner", predicate="within")
j["uns"] = np.where(j.d_nearest_m > 800, j["pop"], 0.0); j["uns400"] = np.where(j.d_nearest_m > 400, j["pop"], 0.0)
a = j.groupby("id").agg(wp=("pop", "sum"), uns=("uns", "sum"), uns400=("uns400", "sum")).reset_index()
H = H.merge(a, on="id", how="left").fillna({"wp": 0, "uns": 0, "uns400": 0}); H = H[H.wp > 50].reset_index(drop=True)
print(len(H), "hexes, WorldPop", H.wp.sum(), "unserved800", H.uns.sum())
out = {}
for name, meas, cen in [("sampled20", H.uns, False), ("centroid", H.uns, True)]:
    r = ss.scan(H, H.wp, meas, k=20, centroid=cen, reps=499)
    c = r["clusters"]; c["pop_m"] = c["pop"] / 1e6
    out[name] = dict(n_windows=r["n_windows"], null_max_p95_perm=float(np.percentile(r["nullB"], 95)), null_max_p95_poisson=float(np.percentile(r["nullA"], 95)), clusters=c.drop(columns="regions").to_dict("records"), regions=[x for x in c["regions"]])
    print(name, "\n", c[["cx", "cy", "radius_km", "llr", "rel_risk", "pop_m", "share", "p_poisson", "p_perm"]].round(3).to_string())
json.dump(out, open("data/processed/scan_hex_worldpop.json", "w"), default=float)
H.to_file("data/raw/hex_units.geojson", driver="GeoJSON")
