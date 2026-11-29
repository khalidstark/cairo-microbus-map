"""Cached TomTom client. Key read at runtime from the sibling .env, sent only to api.tomtom.com, never printed or stored.
Every response is cached under data/raw/tomtom2/ (git-ignored); call counts are logged without the key."""
import json, os, time, hashlib, requests
ENV = "/Users/khalid/projects/cairo-traffic/.env"
_KEY = None
def _key():
    global _KEY
    if _KEY is None: _KEY = next(l.split("=", 1)[1].strip() for l in open(ENV) if l.startswith("TOMTOM_API_KEY="))
    return _KEY
def _cached(tag, url, params, sleep=0.3):
    h = hashlib.md5((tag + url + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    d = "data/raw/tomtom_flow" if "flowSegment" in url else "data/raw/tomtom2"; fp = f"{d}/{h}.json"
    if os.path.exists(fp): return json.load(open(fp))
    for attempt in range(3):
        try:
            r = requests.get(url, params={**params, "key": _key()}, timeout=60)
        except requests.RequestException: time.sleep(2); continue
        if r.status_code == 200: out = r.json(); break
        if r.status_code == 429: time.sleep(5); continue
        out = {"error": r.status_code}; break
    else: out = {"error": "fail"}
    if out.get("error") not in (429, "fail"): json.dump(out, open(fp, "w"))
    with open("data/raw/tomtom_calls_map2.log", "a") as f: f.write(f"{time.strftime('%F %T')} {url.split('/')[-3] if 'calculate' in url else 'flow'} {'ok' if 'error' not in out else out['error']}\n")
    time.sleep(sleep); return out
def route(pts, depart, mode="car", with_geom=False, all_times=False):
    """pts: [(lat,lon),...]; returns dict(len_m,time_s,free_s,hist_s[,geom])"""
    loc = ":".join(f"{a:.6f},{b:.6f}" for a, b in pts)
    prm = {"traffic": "true", "departAt": depart, "routeType": "fastest", "travelMode": mode}
    if with_geom: prm["routeRepresentation"] = "polyline"
    if all_times: prm["computeTravelTimeFor"] = "all"
    o = _cached("r", f"https://api.tomtom.com/routing/1/calculateRoute/{loc}/json", prm)
    if "routes" not in o: return None
    s = o["routes"][0]["summary"]; res = dict(len_m=s["lengthInMeters"], time_s=s["travelTimeInSeconds"], free_s=s.get("noTrafficTravelTimeInSeconds"), hist_s=s.get("historicTrafficTravelTimeInSeconds"))
    if with_geom: res["geom"] = [(p["latitude"], p["longitude"]) for l in o["routes"][0]["legs"] for p in l["points"]]
    return res
def flow(lat, lon, zoom=14):
    o = _cached("f", f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/{zoom}/json", {"point": f"{lat:.5f},{lon:.5f}", "unit": "KMPH"})
    return o.get("flowSegmentData")
