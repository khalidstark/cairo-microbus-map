"""Prepare TfC OD trips (CC BY-NC) inside the study box and precompute street-network access sets for every endpoint."""
import json, pickle, sys, numpy as np, pandas as pd
sys.path.insert(0, "src"); import router, walkgraph
F = "/Users/khalid/projects/cairo-microbus-feeder/data/raw/tfc/trip_lines.json"
rows = []
for k, f in enumerate(json.load(open(F))["features"]):
    p = f["properties"]; c = f["geometry"]["coordinates"]
    rows.append(dict(tid=k, mode=p["mode"], purpose=p["trip_purpose"], date=p["survey_date"], t=p["survey_time"], olon=c[0][0], olat=c[0][1], dlon=c[-1][0], dlat=c[-1][1], income=p["income"], age=p["age"], gender=p["gender"]))
T = pd.DataFrame(rows); T["hr"] = T.t.str[:2].astype(int)
kx, ky = 96.46, 110.57
T["euclid_km"] = np.hypot((T.dlon - T.olon) * kx, (T.dlat - T.olat) * ky)
box = T.olon.between(30.95, 31.73) & T.dlon.between(30.95, 31.73) & T.olat.between(29.75, 30.27) & T.dlat.between(29.75, 30.27)
T = T[box & (T.euclid_km >= 0.8) & (T.hr >= 6) & (T.hr <= 23) & ~T["mode"].str.contains("truck|axle|pickup|other", regex=True)].reset_index(drop=True)
print(len(T), "trips"); T.to_parquet("data/raw/gap_trips.parquet")
net = router.Net(); W = walkgraph.Walk(net.stops); acc = {}
for i, r in T.iterrows():
    acc[(i, "o")] = W.stops_within(r.olat, r.olon); acc[(i, "d")] = W.stops_within(r.dlat, r.dlon)
    if i % 1000 == 0: print(i, flush=True)
pickle.dump(acc, open("data/raw/gap_access.pkl", "wb"))
