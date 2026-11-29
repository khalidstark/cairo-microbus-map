"""Districts, desert clusters, KPIs, web exports (desert.geojson, gaps.geojson, kpis.json)."""
import json, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import box, Point, LineString
from sklearn.cluster import DBSCAN
from common import hav
P = pd.read_parquet("data/processed/cells.parquet"); net = json.load(open("data/processed/network.json")); nm = json.load(open("data/processed/netmetrics.json"))
g = gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.lon, P.lat), crs=4326)
adm = gpd.read_file("data/raw/adm/egy_adm2.geojson"); adm = adm[adm.intersects(box(30.95, 29.7, 31.85, 30.3))].copy()
adm["name"] = adm.shapeName; adm = adm.dissolve("name", as_index=False)
j = gpd.sjoin(g, adm[["name", "geometry"]], how="left", predicate="within"); P["district"] = j.name.values
P["district"] = P.district.fillna("Outside mapped districts")
# ---- district table (study area = cells with a district; pop-weighted)
def agg(d):
    pop = d["pop"].sum(); w = d["pop"]
    return pd.Series({"pop": pop, "pct_400m": 100 * w[d.n_stops_400 > 0].sum() / pop, "pct_800m": 100 * w[d.n_stops_800 > 0].sum() / pop, "mean_access": float((d.access_score * w).sum() / pop),
                      "pop_no_stop_800": w[d.n_stops_800 == 0].sum(), "reach45_med": float(d.reach45_pop.dropna().median()) if d.reach45_pop.notna().any() else np.nan, "tph_400_median": float(d.tph_400.median())})
D = P.groupby("district").apply(agg, include_groups=False).reset_index(); D = D[D["pop"] >= 20000].copy()
D["surveyed"] = D.pct_800m > 0
D["desert_score"] = (100 - D.mean_access).round(1); D = D.sort_values("pop_no_stop_800", ascending=False)
# ---- desert clusters => proposed feeder corridors
hubs = pd.DataFrame(nm["top_hubs"]); metro = [s for s in net["stops"] if s["id"].startswith("M")]
anchors = pd.concat([hubs[hubs.n_routes >= 30][["name", "lat", "lon"]], pd.DataFrame([{"name": s["n"], "lat": s["lat"], "lon": s["lon"]} for s in metro])])
des = P[(P.n_stops_800 == 0) & (P["pop"] >= 1000)].copy()
cl = DBSCAN(eps=0.012, min_samples=3).fit(des[["lon", "lat"]].values, sample_weight=None); des["cl"] = cl.labels_
gaps = []
for c, d in des[des.cl >= 0].groupby("cl"):
    pop = d["pop"].sum(); lat = np.average(d.lat, weights=d["pop"]); lon = np.average(d.lon, weights=d["pop"])
    dd = hav(lat, lon, anchors.lat.values, anchors.lon.values); i = int(dd.argmin())
    gaps.append({"cluster": int(c), "pop_unserved": float(pop), "cells": len(d), "lat": lat, "lon": lon, "dist_to_anchor_km": float(dd[i]), "anchor": anchors.iloc[i]["name"], "alat": float(anchors.iloc[i].lat), "alon": float(anchors.iloc[i].lon),
                 "district": d.district.mode().iloc[0]})
G = pd.DataFrame(gaps); G = G[G.dist_to_anchor_km <= 12].sort_values("pop_unserved", ascending=False).head(15)  # feeders longer than 12 km are not feeders
# demand assumptions (flagged): 1.0 daily transit trips per resident, 25% captured by a new feeder
G["est_daily_riders"] = (G.pop_unserved * 1.0 * 0.25).round(-2)
G["est_vehicle_need"] = np.ceil(G.est_daily_riders / (14 * 12)).astype(int)  # 14-seat microbus ~12 loaded trips/day equivalent (assumption)
json.dump({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"name": f"Proposed feeder: {r.district} -> {r.anchor}", "pop_unserved": int(r.pop_unserved), "km": round(r.dist_to_anchor_km, 1), "est_daily_riders": int(r.est_daily_riders), "vehicles": int(r.est_vehicle_need)},
    "geometry": {"type": "LineString", "coordinates": [[r.lon, r.lat], [r.alon, r.alat]]}} for r in G.itertuples()]}, open("web/data/gaps.geojson", "w"))
# ---- desert.geojson (500 m cells with pop>=150)
h = P.cell_deg.iloc[0] / 2; C = P[P["pop"] >= 150]
feats = [{"type": "Feature", "properties": {"pop": int(r.pop), "stops_400m": int(r.n_stops_400), "pop_access_score": round(r.access_score), "desert_score": round(r.desert_score), "district": r.district},
          "geometry": {"type": "Polygon", "coordinates": [[[round(r.lon - h, 4), round(r.lat - h, 4)], [round(r.lon + h, 4), round(r.lat - h, 4)], [round(r.lon + h, 4), round(r.lat + h, 4)], [round(r.lon - h, 4), round(r.lat + h, 4)], [round(r.lon - h, 4), round(r.lat - h, 4)]]]}} for r in C.itertuples()]
json.dump({"type": "FeatureCollection", "features": feats}, open("web/data/desert.geojson", "w"), separators=(",", ":"))
surv = set(D[D.surveyed].district); S_ = P[P.district.isin(surv)]; st_ = S_["pop"].sum()
stats_surveyed = {"districts_surveyed": len(surv), "districts_no_mapped_stop": int((~D.surveyed).sum()), "pop_surveyed": float(st_), "pct_400m": float(100 * S_["pop"][S_.n_stops_400 > 0].sum() / st_), "pct_800m": float(100 * S_["pop"][S_.n_stops_800 > 0].sum() / st_)}
json.dump(stats_surveyed, open("data/processed/surveyed_stats.json", "w"), indent=1); print(stats_surveyed)
tot = P["pop"].sum(); ins = P[P.district != "Outside mapped districts"]
cal = json.load(open("data/processed/calibration.json"))["summary"]
lines = json.load(open("web/data/lines.geojson"))["features"]; km_all = sum(f["properties"]["km"] for f in lines)
reach = P.dropna(subset=["reach45_pop"]); wr = np.average(reach.reach45_pop, weights=reach["pop"])
kpis = {"headline": [
  {"label": "Residents within 400 m of a mapped stop", "value": f"{100 * P['pop'][P.n_stops_400 > 0].sum() / tot:.0f}%", "sub": f"{tot / 1e6:.1f} M people in study area (WorldPop 2020)"},
  {"label": "Residents within 800 m", "value": f"{100 * P['pop'][P.n_stops_800 > 0].sum() / tot:.0f}%", "sub": f"{P['pop'][P.n_stops_800 == 0].sum() / 1e6:.1f} M have no mapped stop within 800 m"},
  {"label": "Where the survey reached", "value": f"{stats_surveyed['pct_400m']:.0f}% / {stats_surveyed['pct_800m']:.0f}%", "sub": f"within 400 m / 800 m, counting only the {stats_surveyed['districts_surveyed']} districts with any mapped stop ({stats_surveyed['pop_surveyed'] / 1e6:.1f} M people)"},
  {"label": "Routes / stops", "value": f"{nm['routes']} / {nm['stops']}", "sub": f"{nm['patterns']} directional patterns, {km_all:,.0f} km of route-direction length"},
  {"label": "Reach in 45 min (08:00)", "value": f"{wr / 1e6:.1f} M", "sub": "people reachable by transit, population-weighted mean over cells with at least 800 residents"}],
  "districts": [{"name": r.district, "pop": int(r["pop"]), "pct_400m": round(r.pct_400m, 1), "pct_800m": round(r.pct_800m, 1), "desert_score": r.desert_score, "surveyed": bool(r.surveyed), "pop_no_stop_800": int(r.pop_no_stop_800)} for _, r in D.head(40).iterrows()],
  "gaps": G[["district", "anchor", "pop_unserved", "dist_to_anchor_km", "est_daily_riders", "est_vehicle_need"]].round(1).to_dict("records")}
json.dump(kpis, open("web/data/kpis.json", "w"), indent=1, default=float); D.to_csv("data/processed/districts.csv", index=False); G.to_csv("data/processed/gaps.csv", index=False)
print(json.dumps(kpis["headline"], indent=1)); print(D.head(12).round(1).to_string()); print(G.head(8)[["district", "anchor", "pop_unserved", "dist_to_anchor_km", "est_daily_riders"]].round(1).to_string())
import os; print({f: round(os.path.getsize("web/data/" + f) / 1e6, 2) for f in os.listdir("web/data")})
