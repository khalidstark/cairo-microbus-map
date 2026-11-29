"""True free-flow (noTraffic) travel time for the 44 hourly corridors via computeTravelTimeFor=all (one call each, 08:00)."""
import json, sys
sys.path.insert(0, "src"); import tomtom_client as tt
net = json.load(open("data/processed/network.json")); S = net["stops"]; pats = {p["id"]: p for p in net["patterns"]}
H = json.load(open("data/processed/tomtom_hourly.json")); out = {}
for pid in sorted({r["pattern"] for r in H}):
    p = pats[pid]; n = len(p["stops"]); pts = [(S[i]["lat"], S[i]["lon"]) for i in (p["stops"][0], p["stops"][n // 2], p["stops"][-1])]
    r = tt.route(pts, "2026-12-06T08:00:00+02:00", all_times=True)
    if r: out[pid] = r
json.dump(out, open("data/processed/tomtom_freeflow.json", "w")); print(len(out), list(out.values())[0])
