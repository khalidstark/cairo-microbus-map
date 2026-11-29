"""Write compact web assets for the new views into web/data/."""
import json, os, sys, numpy as np, pandas as pd, geopandas as gpd
from pyproj import Transformer
from shapely.geometry import Point
U = Transformer.from_crs(32636, 4326, always_xy=True)
os.makedirs("web/data", exist_ok=True)
adm = gpd.read_file("data/raw/adm/egy_adm2.geojson")[["shapeName", "geometry"]].dissolve("shapeName", as_index=False)
cent = adm.to_crs(32636).assign(geometry=lambda d: d.geometry.centroid).to_crs(4326)
def nearest_name(lon, lat):
    d = np.hypot((cent.geometry.x - lon) * 96.4, (cent.geometry.y - lat) * 110.6); return cent.shapeName.iloc[int(d.argmin())]
def scan_export(src, dst, label):
    S = json.load(open(src)); feats = []
    for kind in ("sampled20", "centroid"):
        if kind not in S: continue
        for k, c in enumerate(S[kind]["clusters"]):
            lon, lat = U.transform(c["cx"], c["cy"]); circ = Point(c["cx"], c["cy"]).buffer(c["radius_km"] * 1000, 48)
            coords = [list(U.transform(x, y)) for x, y in circ.exterior.coords]
            feats.append({"type": "Feature", "properties": dict(method=kind, rank=k + 1, near=nearest_name(lon, lat), radius_km=c["radius_km"], pop=int(c["pop"]), unserved=int(c["unserved"]), share=round(c["share"], 3), rel_risk=round(c["rel_risk"], 2), p_poisson=c["p_poisson"], p_perm=c["p_perm"], significant=bool(c["p_perm"] <= 0.05), units=label), "geometry": {"type": "Polygon", "coordinates": [[[round(a, 5), round(b, 5)] for a, b in coords]]}})
    json.dump({"type": "FeatureCollection", "features": feats}, open(dst, "w"))
    return len(feats)
if __name__ == "__main__":
    print(scan_export("data/processed/scan_hex_worldpop.json", "web/data/scan_clusters.geojson", "TfC hexagons x WorldPop"))
    T = json.load(open("data/processed/tod_model.json")); json.dump(T, open("web/data/tod.json", "w"))
