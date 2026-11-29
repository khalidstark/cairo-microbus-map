"""Hourly TomTom (traffic=true, Sunday 2026-12-06) on 44 sampled bus corridors (first/middle/last stop), hours 06-22. Cached."""
import json, sys, numpy as np
sys.path.insert(0, "src"); import tomtom_client as tt
net = json.load(open("data/processed/network.json")); S = net["stops"]
old = {r["pattern"] for r in json.load(open("data/processed/tomtom_corridors.json"))}
pats = {p["id"]: p for p in net["patterns"]}
ids = sorted(old)[::2][:44]
rows = []
for pid in ids:
    p = pats[pid]; n = len(p["stops"]); pts = [(S[i]["lat"], S[i]["lon"]) for i in (p["stops"][0], p["stops"][n // 2], p["stops"][-1])]
    for h in list(range(3, 4)) + list(range(6, 23)):
        r = tt.route(pts, f"2026-12-06T{h:02d}:00:00+02:00")
        if r: rows.append(dict(pattern=pid, agency=p["agency"], hour=h, lat=S[p["stops"][n//2]]["lat"], lon=S[p["stops"][n//2]]["lon"], **r))
    print(pid, len(rows), flush=True)
json.dump(rows, open("data/processed/tomtom_hourly.json", "w"))
