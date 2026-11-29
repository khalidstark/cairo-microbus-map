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
    

def gap_export():
    S = json.load(open("data/processed/gap/gap_summary_base.json")); h = S["headline"]
    keep = dict(headline={k: (v["value"] if isinstance(v, dict) else v) for k, v in h.items()}, headline_ci={k: v["ci95"] for k, v in h.items() if isinstance(v, dict)}, components_median_min=S["components_median_min"], bounds=S["bounds"],
                sensitivity=S["sensitivity"], car_model=S["car_model"], price_of_fast_access=S["price_of_fast_access"], distance=S["breakdowns"]["distance_km"], hour=S["breakdowns"]["hour"], worst_districts=S["worst_districts"], best_districts=S["best_districts"], caveats=S["caveats"])
    try: keep["tod_effect"] = json.load(open("data/processed/gap/gap_tod_compare.json"))
    except Exception: pass
    json.dump(keep, open("web/data/gap_summary.json", "w"), default=float)
    for n in ("districts", "od"):
        open(f"web/data/gap_{n}.geojson", "w").write(open(f"data/processed/gap/gap_{n}_base.geojson").read())
if __name__ == "__main__": gap_export()

def disruption_export():
    D = json.load(open("data/processed/disruption.json")); C = pd.read_parquet("data/processed/disruption_cells.parquet")
    scen = [("Metro line 1 down", "m1"), ("Metro line 2 down", "m2"), ("Metro line 3 down", "m3"), ("Downtown metro trunk", "trunk"), ("Bus corridor 1", "b1"), ("Bus corridor 2", "b2"), ("Bus corridor 3", "b3"), ("Bus corridor 4", "b4")]
    cols = {c: c for c in C.columns if c.startswith("loss_")}; feats = []
    keys = sorted(cols)  # order of scenarios as written
    names = [s["scenario"] for s in D["table"] if s["profile"] == "general" and s["scenario"] != "baseline"]
    for _, r in C.iterrows():
        pr = {"pop": int(r["pop"]), "base": int(r.base)}
        for nm, col in zip(names, [c for c in C.columns if c.startswith("loss_")]): pr["l_" + {"Metro line 1 down": "m1", "Metro line 2 down": "m2", "Metro line 3 down": "m3"}.get(nm, "trunk" if nm.startswith("Downtown") else "b" + nm.split()[2])] = int(max(r[col], 0) // 1000)
        feats.append({"type": "Feature", "properties": pr, "geometry": {"type": "Point", "coordinates": [round(r.lon, 4), round(r.lat, 4)]}})
    json.dump({"type": "FeatureCollection", "features": feats}, open("web/data/disruption_cells.geojson", "w"))
    json.dump(D, open("web/data/disruption.json", "w"))
if __name__ == "__main__": disruption_export()


def tod_export():
    T = json.load(open("data/processed/tod_model.json")); P = json.load(open("data/processed/calibration_profile.json"))
    T["tfc_raw_profile_vs_midday"] = {str(round(int(k) / 3600, 2)): v for k, v in P["tfc_raw_profile_vs_midday"].items()}
    T["old_calibration_factors"] = {str(round(int(k) / 3600, 2)): v for k, v in json.load(open("data/processed/time_factors.json")).items()}
    json.dump(T, open("web/data/tod.json", "w"))
if __name__ == "__main__": tod_export()
