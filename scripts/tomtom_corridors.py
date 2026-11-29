"""Sample bus patterns, query TomTom Routing (traffic=true, departAt) for several times of day; cache responses in data/raw/tomtom.
Key is read at runtime from the sibling project's .env, used only against api.tomtom.com, never printed."""
import json, os, sys, time, hashlib, requests, numpy as np
sys.path.insert(0, "src")
ENV = "/Users/khalid/projects/cairo-traffic/.env"
KEY = next(l.split("=", 1)[1].strip() for l in open(ENV) if l.startswith("TOMTOM_API_KEY="))
net = json.load(open("data/processed/network.json")); S = net["stops"]
rng = np.random.default_rng(7)
pats = [p for p in net["patterns"] if p["mode"] == "bus" and 6 <= p["cum_km"][-1] <= 35]
byag = {}
for p in pats: byag.setdefault(p["agency"], []).append(p)
sel = []
for ag, L in byag.items():
    k = {"P_O_14": 40, "CTA": 20, "CTA_M": 12, "COOP": 8, "P_B_8": 6, "MM": 3}.get(ag, 3)
    idx = rng.choice(len(L), min(k, len(L)), replace=False); sel += [L[i] for i in idx]
TIMES = {"night03": "2026-12-06T03:00:00+02:00", "am_peak08": "2026-12-06T08:00:00+02:00", "midday13": "2026-12-06T13:00:00+02:00", "pm_peak17": "2026-12-06T17:30:00+02:00", "evening21": "2026-12-06T21:00:00+02:00"}
def call(pid, wps, tname, t):
    h = hashlib.md5(f"{pid}{tname}".encode()).hexdigest(); fp = f"data/raw/tomtom/{h}.json"
    if os.path.exists(fp): return json.load(open(fp))
    loc = ":".join(f"{S[i]['lat']},{S[i]['lon']}" for i in wps)
    r = requests.get(f"https://api.tomtom.com/routing/1/calculateRoute/{loc}/json", params={"key": KEY, "traffic": "true", "departAt": t, "routeType": "fastest", "travelMode": "car"}, timeout=60)
    if r.status_code != 200: print("HTTP", r.status_code, tname); return None
    s = r.json()["routes"][0]["summary"]; out = {"pattern": pid, "t": tname, **{k: s.get(k) for k in ("lengthInMeters", "travelTimeInSeconds", "noTrafficTravelTimeInSeconds", "historicTrafficTravelTimeInSeconds")}}
    json.dump(out, open(fp, "w")); time.sleep(0.35); return out
rows = []
for p in sel:
    n = len(p["stops"]); wps = [p["stops"][0], p["stops"][n // 2], p["stops"][-1]]
    for tn, t in TIMES.items():
        o = call(p["id"], wps, tn, t)
        if o: rows.append(o)
json.dump(rows, open("data/processed/tomtom_corridors.json", "w")); print(len(sel), "patterns,", len(rows), "responses")
