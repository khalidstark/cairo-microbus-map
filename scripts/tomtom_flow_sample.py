"""TomTom Flow Segment Data at 130 points (44 corridor midpoints + 86 random stops): segment polyline, frc, current/free-flow speed. Cached."""
import json, sys, numpy as np
sys.path.insert(0, "src"); import tomtom_client as tt
net = json.load(open("data/processed/network.json")); S = net["stops"]; H = json.load(open("data/processed/tomtom_hourly.json"))
pts = {(round(r["lat"], 5), round(r["lon"], 5)) for r in H}; rng = np.random.default_rng(21)
for i in rng.choice(len(S), 86, replace=False): pts.add((round(S[i]["lat"], 5), round(S[i]["lon"], 5)))
rows = []
for lat, lon in sorted(pts):
    f = tt.flow(lat, lon)
    if f: rows.append(dict(lat=lat, lon=lon, frc=f.get("frc"), cur=f.get("currentSpeed"), free=f.get("freeFlowSpeed"), conf=f.get("confidence"), coords=[(c["latitude"], c["longitude"]) for c in f["coordinates"]["coordinate"]]))
json.dump(rows, open("data/processed/tomtom_flow_segments.json", "w")); print(len(rows))
