"""Step-free / wheelchair service coverage using TfC trip flags (GTFS wheelchair_accessible) and metro."""
import json, numpy as np, pandas as pd
from scipy.spatial import cKDTree
net = json.load(open("data/processed/network.json")); t = pd.read_csv("data/raw/gtfs_tfc/trips.txt")
acc_routes = set(t[t.wheelchair_accessible == 1].route_id) ; unk = set(t[t.wheelchair_accessible.isna()].route_id) - acc_routes; no = set(t[t.wheelchair_accessible == 2].route_id)
S = net["stops"]; acc_stops = set(); allbus = set()
for p in net["patterns"]:
    if p["mode"] == "metro" or p["route"] in acc_routes: acc_stops.update(p["stops"])
    allbus.update(p["stops"])
P = pd.read_parquet("data/processed/cells.parquet"); kx = 111.32 * np.cos(np.radians(30.05)) * 1000; ky = 110.57 * 1000
cxy = np.c_[P.lon * kx, P.lat * ky]; sxy = np.array([[s["lon"] * kx, s["lat"] * ky] for s in S])
ids = np.array(sorted(acc_stops)); tr = cKDTree(sxy[ids]); d, _ = tr.query(cxy)
tot = P["pop"].sum(); out = {"routes_total": int(t.route_id.nunique()), "routes_flagged_accessible": len(acc_routes), "routes_flagged_not_accessible": len(no), "routes_unknown": len(unk),
  "pct_routes_with_any_accessible_flag": 100 * len(acc_routes) / t.route_id.nunique(), "microbus_routes_flagged_accessible": int(len({r for r in acc_routes if r.startswith("P_")})),
  "pop_within_400m_of_step_free_service_pct": float(100 * P["pop"][d <= 400].sum() / tot), "pop_within_800m_of_step_free_service_pct": float(100 * P["pop"][d <= 800].sum() / tot),
  "pop_within_800m_of_any_stop_pct": float(100 * P["pop"][P.n_stops_800 > 0].sum() / tot),
  "note": "Step-free service = routes flagged wheelchair_accessible=1 in TfC GTFS plus all metro (flag asserted by the 2016 TfC metro feed, not verified: station lifts/ramps unknown). Stop-level, footway, kerb and crossing quality NOT assessable: OSM Cairo coverage too thin / fetch limits (see DATA_QUALITY.md)."}
json.dump(out, open("data/processed/accessibility_gap.json", "w"), indent=1); print(json.dumps(out, indent=1))
