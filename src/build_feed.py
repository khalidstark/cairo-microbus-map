"""Clean TfC GTFS, add OSM-derived metro lines, write multimodal GTFS + web network export. Logs every fix to data/processed/fixes.json"""
import json, zipfile, io, os
import numpy as np, pandas as pd
from shapely.geometry import LineString
from common import *
RAW = "data/raw"; OUT = "data/processed"; os.makedirs(OUT, exist_ok=True)
fixes = []
def log(k, n, note): fixes.append({"fix": k, "affected": int(n), "note": note}); print(k, n)

d = f"{RAW}/gtfs_tfc/"
agency = pd.read_csv(d + "agency.txt"); routes = pd.read_csv(d + "routes.txt"); trips = pd.read_csv(d + "trips.txt")
stops = pd.read_csv(d + "stops.txt"); st = pd.read_csv(d + "stop_times.txt"); freq = pd.read_csv(d + "frequencies.txt")
shapes = pd.read_csv(d + "shapes.txt").sort_values(["shape_id", "shape_pt_sequence"])

# F1 stale calendar
cal = pd.DataFrame([{"service_id": "Ground_Daily", **{k: 1 for k in "monday tuesday wednesday thursday friday saturday sunday".split()}, "start_date": 20261101, "end_date": 20271231}])
log("calendar_extended", 1, "Source calendar expired 2021-09-29; re-dated to 2026-11-01..2027-12-31 (assumption: 2019 survey still represents service)")
# F2 headway floor
low = freq.headway_secs < 60
freq.loc[low, "headway_secs"] = 60
log("headway_floor_60s", low.sum(), "Headways <60 s (min 12 s) are not credible for one route; floored to 60 s")
log("headway_over_2h_kept", (freq.headway_secs > 7200).sum(), "Windows with headway >2 h kept as in source (flagged, sparse/low-confidence)")
# F3 fast legs
st = st.merge(stops[["stop_id", "stop_lat", "stop_lon"]], on="stop_id").sort_values(["trip_id", "stop_sequence"]).reset_index(drop=True)
g = st.groupby("trip_id")
st["d"] = hav(g.stop_lat.shift(), g.stop_lon.shift(), st.stop_lat, st.stop_lon).fillna(0)
st["arr"] = st.arrival_time.map(hms); st["dep"] = st.departure_time.map(hms)
st["leg"] = st.arr - g.dep.shift()
st["v"] = st.d / (st.leg / 3600)
bad = (st.v > 80) | (st.leg <= 0)
bad &= st.stop_sequence > st.groupby("trip_id").stop_sequence.transform("min")
log("fast_or_nonpositive_legs_retimed", bad.sum(), "Legs >80 km/h or <=0 s re-timed at 25 km/h (min 20 s); later stops shifted")
if bad.any():
    adj = np.where(bad, np.maximum(20, st.d / 25 * 3600) - st.leg.fillna(0), 0)
    st["shift"] = pd.Series(adj, index=st.index).groupby(st.trip_id).cumsum()
    st["arr"] = (st.arr + st["shift"]).round().astype(int); st["dep"] = (st.dep + st["shift"]).round().astype(int)
# F4 unused stops
used = set(st.stop_id); unused = (~stops.stop_id.isin(used)).sum()
stops = stops[stops.stop_id.isin(used)].copy(); log("unused_stops_dropped", unused, "Stops never served by any trip")
stops["wheelchair_boarding"] = 0

# ---- Metro from OSM relations (L1, L2, L3): stop order from relation, names from node tags
rel = json.load(open(f"{RAW}/osm/routes.json"))["elements"]; nodes = {e["id"]: e for e in json.load(open(f"{RAW}/osm/metro_nodes.json"))["elements"]}
metro_lines = {}
for rid, ref in [(421705, "1"), (421706, "2"), (17625746, "3")]:  # 17625746: Adly Mansour -> Cairo University (longest L3 member list)
    e = next(x for x in rel if x["id"] == rid)
    seq = [(m["ref"], m["lat"], m["lon"]) for m in e["members"] if m["type"] == "node" and m["role"].startswith("stop")]
    # L1 relation goes Helwan->El Marg; keep as given
    metro_lines[ref] = {"colour": e["tags"].get("colour", "#888"), "seq": seq, "from": e["tags"].get("from"), "to": e["tags"].get("to"), "osm_rel": rid}
# measure metro speed/dwell from TfC 2016 Metro GTFS (L1)
ms = pd.read_csv(f"{RAW}/gtfs_metro/stop_times.txt").merge(pd.read_csv(f"{RAW}/gtfs_metro/stops.txt")[["stop_id", "stop_lat", "stop_lon"]], on="stop_id")
ms = ms[ms.trip_id == "T_L1_N"].sort_values("stop_sequence")
ms["a"] = ms.arrival_time.map(hms); ms["dp"] = ms.departure_time.map(hms)
dist = hav(ms.stop_lat.shift(), ms.stop_lon.shift(), ms.stop_lat, ms.stop_lon)
dwell = float((ms.dp - ms.a).median()); run = (ms.a - ms.dp.shift()); METRO_V = float((dist[1:].sum()) / (run[1:].sum() / 3600))
print("metro measured run speed km/h", METRO_V, "dwell", dwell)
METRO_PEAK, METRO_OFF = 180, 300  # ASSUMPTION headways (s); TfC 2016 nominal 104-162 s considered optimistic
mstops, mroutes, mpat = [], [], []
for ref, L in metro_lines.items():
    ids = []
    for i, (nid, la, lo) in enumerate(L["seq"]):
        t = nodes.get(nid, {}).get("tags", {}); sid = f"M{ref}_{nid}"
        mstops.append({"stop_id": sid, "stop_name": t.get("name:en") or t.get("name") or sid, "stop_name_ar": t.get("name"), "stop_lat": la, "stop_lon": lo, "wheelchair_boarding": 0}); ids.append(sid)
    mroutes.append({"route_id": f"METRO_L{ref}", "agency_id": "NAT_METRO", "route_short_name": f"M{ref}", "route_long_name": f"Cairo Metro Line {ref}", "route_type": 1, "route_color": L["colour"].lstrip("#")})
    mpat.append((f"METRO_L{ref}", ids))
mst = pd.DataFrame(mstops); log("metro_stations_from_osm", len(mst), "Metro L1-L3 stops from OSM route relations 421705/421706/17625746; L3 relation ends at Cairo University (OSM mapping incomplete vs. full 34 stations)")

# ---- TomTom time-of-day calibration of bus run times (factors from src/calibrate.py; absent on first pass)
st_rawtimes = st[["trip_id", "stop_id", "stop_sequence", "arr", "dep"]].copy()
FACT = f"{OUT}/time_factors.json"
if os.path.exists(FACT):
    fac = {int(k): v for k, v in json.load(open(FACT)).items()}
    wstart = freq.assign(a=freq.start_time.map(hms)).set_index("trip_id").a
    st["wf"] = st.trip_id.map(wstart).map(fac).fillna(1.0)
    t0 = st.groupby("trip_id").arr.transform("first")
    st["arr"] = (t0 + (st.arr - t0) * st.wf).round().astype(int); st["dep"] = (t0 + (st.dep - t0) * st.wf).round().astype(int)
    log("tomtom_time_of_day_calibration", len(st), f"Run times scaled per window by factors {fac}")

# ---- Assemble multimodal GTFS tables
allstops = pd.concat([stops[["stop_id", "stop_name", "stop_lat", "stop_lon", "wheelchair_boarding"]], mst[["stop_id", "stop_name", "stop_lat", "stop_lon", "wheelchair_boarding"]]])
agency_all = pd.concat([agency, pd.DataFrame([{"agency_id": "NAT_METRO", "agency_name": "Cairo Metro (NAT)", "agency_url": "https://cairometro.gov.eg", "agency_timezone": "Africa/Cairo", "agency_lang": "en"}])])
# fares per route (route-level length from stops of the first trip, haversine sum)
trips = trips.merge(st.groupby("trip_id").d.sum().rename("km"), on="trip_id")
rkm = trips.groupby("route_id").km.mean()
routes["route_color"] = routes.agency_id.map({"P_O_14": "F28C28", "P_B_8": "E5B800", "COOP": "8E5BD0", "CTA": "1E7DC8", "CTA_M": "1AA99A", "MM": "D1456B", "BOX": "888888"})
routes["route_text_color"] = "FFFFFF"
routes["mean_km"] = routes.route_id.map(rkm)
ragency = routes.set_index("route_id").agency_id
fare_attr = [{"fare_id": f"{a}_{p}", "price": p, "currency_type": "EGP", "payment_method": 0, "transfers": 0, "agency_id": a} for a, p in sorted({(ragency[r], microbus_fare(k)) for r, k in rkm.items()})]
fare_attr += [{"fare_id": f"NAT_METRO_{p}", "price": float(p), "currency_type": "EGP", "payment_method": 0, "transfers": 0, "agency_id": "NAT_METRO"} for p in (10, 12, 15, 20)]
fare_rules = pd.DataFrame([{"fare_id": f"{ragency[r]}_{microbus_fare(k)}", "route_id": r} for r, k in rkm.items()])

# metro trips/frequencies/stop_times
WINS = [(hms(a), hms(b)) for a, b in freq[["start_time", "end_time"]].drop_duplicates().itertuples(index=False)]
m_trips, m_st, m_freq = [], [], []
for rid, ids in mpat:
    for dirn, seq in [(0, ids), (1, ids[::-1])]:
        tid = f"{rid}_{dirn}"; sh = f"{rid}_shape{dirn}"
        m_trips.append({"route_id": rid, "service_id": "Ground_Daily", "trip_id": tid, "direction_id": dirn, "shape_id": sh, "wheelchair_accessible": 1})
        t = 0; prev = None
        for i, sid in enumerate(seq):
            r = mst[mst.stop_id == sid].iloc[0]
            if prev is not None: t += hav(prev[0], prev[1], r.stop_lat, r.stop_lon) / METRO_V * 3600
            m_st.append({"trip_id": tid, "arrival_time": fmt(21600 + t), "departure_time": fmt(21600 + t + dwell), "stop_id": sid, "stop_sequence": i + 1}); t += dwell; prev = (r.stop_lat, r.stop_lon)
        for a, b in WINS:
            peak = (7 * 3600 <= a < 10 * 3600) or (15 * 3600 <= a < 19 * 3600)
            m_freq.append({"trip_id": tid, "start_time": fmt(a), "end_time": fmt(b), "headway_secs": METRO_PEAK if peak else METRO_OFF})
# metro shapes = straight station-to-station polylines
m_shape = []
for rid, ids in mpat:
    for dirn, seq in [(0, ids), (1, ids[::-1])]:
        for i, sid in enumerate(seq):
            r = mst[mst.stop_id == sid].iloc[0]; m_shape.append({"shape_id": f"{rid}_shape{dirn}", "shape_pt_sequence": i + 1, "shape_pt_lat": r.stop_lat, "shape_pt_lon": r.stop_lon})
trips_all = pd.concat([trips[["route_id", "service_id", "trip_id", "direction_id", "shape_id", "wheelchair_accessible"]], pd.DataFrame(m_trips)])
trips_all["wheelchair_accessible"] = trips_all.wheelchair_accessible.astype("Int64")
st_all = pd.concat([st.assign(arrival_time=st.arr.map(fmt), departure_time=st.dep.map(fmt))[["trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"]], pd.DataFrame(m_st)])
freq_all = pd.concat([freq, pd.DataFrame(m_freq)])
routes_all = pd.concat([routes[["route_id", "agency_id", "route_short_name", "route_long_name", "route_type", "route_color", "route_text_color"]], pd.DataFrame(mroutes)])
shapes_all = pd.concat([shapes, pd.DataFrame(m_shape)])
feed_info = pd.DataFrame([{"feed_publisher_name": "GIW26 Cairo Microbus Map (derived)", "feed_publisher_url": "https://github.com/", "feed_lang": "en", "feed_start_date": 20261101, "feed_end_date": 20271231, "feed_version": "0.1", "feed_contact_email": "n/a@example.org"}])
tables = {"agency": agency_all, "routes": routes_all, "trips": trips_all, "stops": allstops, "stop_times": st_all, "frequencies": freq_all, "calendar": cal, "shapes": shapes_all, "feed_info": feed_info,
          "fare_attributes": pd.DataFrame(fare_attr), "fare_rules": fare_rules}
with zipfile.ZipFile(f"{OUT}/cairo_multimodal_gtfs.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for k, v in tables.items(): z.writestr(k + ".txt", v.to_csv(index=False))
print({k: len(v) for k, v in tables.items()}, os.path.getsize(f"{OUT}/cairo_multimodal_gtfs.zip") / 1e6, "MB")

NETFILE = f"{OUT}/network_raw.json" if os.environ.get("RAWNET") else f"{OUT}/network.json"
# ---- Web/analysis network export (patterns with per-window times)
sidx = {s: i for i, s in enumerate(allstops.stop_id)}
tw = trips_all.merge(freq_all.drop_duplicates("trip_id")[["trip_id"]], on="trip_id")
fq = freq_all.merge(trips_all[["trip_id", "shape_id", "route_id"]], on="trip_id")
fq["a"] = fq.start_time.map(hms)
stt = st_all.copy(); stt["arr"] = stt.arrival_time.map(hms); stt["dep"] = stt.departure_time.map(hms)
if os.environ.get("RAWNET"):
    r_ = st_rawtimes.set_index(["trip_id", "stop_id", "stop_sequence"]); stt = stt.set_index(["trip_id", "stop_id", "stop_sequence"]); m_ = stt.index.isin(r_.index); stt.loc[m_, "arr"] = r_.loc[stt.index[m_], "arr"].values; stt.loc[m_, "dep"] = r_.loc[stt.index[m_], "dep"].values; stt = stt.reset_index()
pats = []
rmeta = routes_all.set_index("route_id"); ag = agency_all.set_index("agency_id").agency_name.to_dict()
sgeom = {}
for sid_, grp in shapes_all.groupby("shape_id"):
    xy = grp[["shape_pt_lon", "shape_pt_lat"]].values
    ls = LineString(xy).simplify(0.00015) if len(xy) > 2 else LineString(xy)
    sgeom[sid_] = [[round(x, 5), round(y, 5)] for x, y in ls.coords]
SC = allstops.set_index("stop_id")
for shape_id, grp in fq.groupby("shape_id"):
    rid = grp.route_id.iloc[0]; wins = {}; base = None
    for r in grp.sort_values("a").itertuples():
        x = stt[stt.trip_id == r.trip_id].sort_values("stop_sequence")
        seq = list(x.stop_id)
        if base is None: base = seq
        if seq != base: raise SystemExit(f"pattern stop mismatch {shape_id}")
        t0 = x.arr.iloc[0]
        wins[r.a] = (r.a, hms(r.end_time), int(r.headway_secs), (x.arr - t0).tolist(), (x.dep - t0).tolist())
    la = SC.loc[base, "stop_lat"].values; lo = SC.loc[base, "stop_lon"].values
    cum = np.concatenate([[0], np.cumsum(hav(la[:-1], lo[:-1], la[1:], lo[1:]))])
    pats.append({"id": shape_id, "route": rid, "short": str(rmeta.loc[rid, "route_short_name"]), "name": rmeta.loc[rid, "route_long_name"], "agency": rmeta.loc[rid, "agency_id"],
                 "mode": "metro" if rmeta.loc[rid, "route_type"] == 1 else "bus", "color": str(rmeta.loc[rid, "route_color"]), "stops": [sidx[s] for s in base], "cum_km": [round(float(c), 3) for c in cum],
                 "wins": [{"s": w[0], "e": w[1], "h": w[2], "arr": w[3], "dep": w[4]} for w in wins.values()]})
net = {"stops": [{"id": r.stop_id, "n": r.stop_name, "lat": round(r.stop_lat, 6), "lon": round(r.stop_lon, 6)} for r in allstops.itertuples()], "patterns": pats,
       "agencies": ag, "geom": {p["id"]: sgeom[p["id"]] for p in pats}}
json.dump(net, open(NETFILE, "w"), separators=(",", ":"))
print("network.json MB", os.path.getsize(NETFILE) / 1e6, len(pats), "patterns")
if not os.environ.get("RAWNET"): json.dump({"fixes": fixes, "metro_speed_kmh": METRO_V, "metro_dwell_s": dwell}, open(f"{OUT}/fixes.json", "w"), indent=1)
