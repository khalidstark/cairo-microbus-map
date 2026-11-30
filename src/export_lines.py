"""Write web/data/lines.geojson (one feature per pattern, for the line map and the route card) from data/processed/network.json.
Headway and ride time are those of the 08:00 window ('peak') and the 13:00 window ('mid'); tph = departures per hour."""
import json
net = json.load(open("data/processed/network.json")); feats = []
def win(p, t): return next((w for w in p["wins"] if w["s"] <= t < w["e"]), p["wins"][0])
for p in net["patterns"]:
    pk, md = win(p, 8 * 3600), win(p, 13 * 3600)
    feats.append({"type": "Feature", "properties": {"id": p["id"], "route": p["route"], "short": p["short"], "name": p["name"], "agency": p["agency"], "agency_name": net["agencies"][p["agency"]],
                  "mode": p["mode"], "color": "#" + p["color"].lstrip("#"), "km": round(p["cum_km"][-1], 1), "stops": len(p["stops"]), "headway_peak_min": round(pk["h"] / 60, 1), "headway_mid_min": round(md["h"] / 60, 1),
                  "tph_peak": round(3600 / pk["h"], 1), "ride_min_peak": round(pk["arr"][-1] / 60, 1)}, "geometry": {"type": "LineString", "coordinates": net["geom"][p["id"]]}})
json.dump({"type": "FeatureCollection", "features": feats}, open("web/data/lines.geojson", "w"), separators=(",", ":")); print(len(feats), "line features")
