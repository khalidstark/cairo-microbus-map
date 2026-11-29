"""Cross-validate src/router.py against Conveyal R5 (via r5py) on random OD pairs. Run with a venv that has r5py + geopandas.
Usage: python scripts/validate_r5.py   (needs data/raw/pbf/egypt-latest.osm.pbf)"""
import sys, datetime, json, numpy as np, pandas as pd, geopandas as gpd
from shapely.geometry import Point
sys.argv += ["--max-memory", "6G"]
import r5py
sys.path.insert(0, "src"); import router
net = router.Net(); rng = np.random.default_rng(11)
P = pd.read_parquet("data/processed/popgrid.parquet"); P = P[(P["pop"] > 1500)]
n = 120; i = rng.choice(len(P), n); j = rng.choice(len(P), n)
O = P.iloc[i][["lon", "lat"]].values; D = P.iloc[j][["lon", "lat"]].values
tn = r5py.TransportNetwork("data/raw/pbf/egypt-latest.osm.pbf", ["data/processed/cairo_multimodal_gtfs.zip"])
dep = datetime.datetime(2026, 12, 6, 8, 0)
rows = []
for k in range(n):
    o = gpd.GeoDataFrame({"id": [0]}, geometry=[Point(*O[k])], crs=4326); d = gpd.GeoDataFrame({"id": [1]}, geometry=[Point(*D[k])], crs=4326)
    try:
        m = r5py.TravelTimeMatrix(tn, origins=o, destinations=d, departure=dep, departure_time_window=datetime.timedelta(minutes=30), percentiles=[50],
              transport_modes=[r5py.TransportMode.TRANSIT, r5py.TransportMode.WALK], max_time=datetime.timedelta(hours=3), speed_walking=4.5)
        r5 = float(m["travel_time_p50"].iloc[0]) if "travel_time_p50" in m else float(m["travel_time"].iloc[0])
    except Exception as e: print("r5 err", e); r5 = np.nan
    pl = net.plan((O[k][1], O[k][0]), (D[k][1], D[k][0]), 8 * 3600)
    mine = (pl["fastest"]["arrive"] - 8 * 3600) / 60 if "fastest" in pl else np.nan
    # add destination walk from stop to destination point
    rows.append({"k": k, "r5_min": r5, "mine_min": mine})
df = pd.DataFrame(rows); df.to_csv("data/processed/r5_validation.csv", index=False)
ok = df.dropna(); print(len(ok), "pairs; corr", ok.r5_min.corr(ok.mine_min), "median diff (mine-r5) min", (ok.mine_min - ok.r5_min).median(), "MAE", (ok.mine_min - ok.r5_min).abs().mean())
