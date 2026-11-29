"""Accessibility under disruption (PARA-FLOW idea, scaled to the data): who loses 45-min population reach when a metro line,
the downtown metro trunk or a high-load microbus corridor fails, for the general rider, step-free riders and slow walkers."""
import sys, json, copy, numpy as np, pandas as pd
from scipy.spatial import cKDTree
sys.path.insert(0, "src"); import router
BASE = json.load(open("data/processed/network.json")); S = BASE["stops"]
kx = 111.32 * np.cos(np.radians(30.05)) * 1000; ky = 110.57 * 1000
sxy = np.array([[s["lon"] * kx, s["lat"] * ky] for s in S])
def xy(lat, lon): return np.array([lon * kx, lat * ky])
def cut(net, pred, keep=lambda p: True):
    """split every pattern at consecutive-stop links for which pred(a_stop,b_stop,pattern) is True; drop patterns failing keep()."""
    out = copy.deepcopy(net); pats = []
    for p in out["patterns"]:
        if not keep(p): continue
        cuts = [i for i in range(len(p["stops"]) - 1) if pred(p["stops"][i], p["stops"][i + 1], p)]
        bounds = [0] + [c + 1 for c in cuts] + [len(p["stops"])]
        for a, b in zip(bounds[:-1], bounds[1:]):
            if b - a < 2: continue
            q = dict(p); q["id"] = p["id"] + f"#{a}"; q["stops"] = p["stops"][a:b]; q["cum_km"] = p["cum_km"][a:b]
            q["wins"] = [dict(w, arr=w["arr"][a:b], dep=w["dep"][a:b]) for w in p["wins"]]; pats.append(q)
    out["patterns"] = pats; return out
# link loads (departures/h at 08:00 summed over patterns) at 150 m cluster level
tree = cKDTree(sxy); lab = np.arange(len(S))
for i, js in enumerate(tree.query_ball_point(sxy, 150)): lab[i] = min(js)
load = {}
for p in BASE["patterns"]:
    if p["mode"] != "bus": continue
    w = [w for w in p["wins"] if w["s"] == 28800][0]; f = 3600 / w["h"]
    for a, b in zip(p["stops"][:-1], p["stops"][1:]):
        la, lb = sorted((lab[a], lab[b]))
        if la != lb: load[(la, lb)] = load.get((la, lb), 0) + f
top = sorted(load.items(), key=lambda kv: -kv[1]); corr = []
for (la, lb), f in top:
    mid = (sxy[la] + sxy[lb]) / 2
    if all(np.hypot(*(mid - c["mid"])) > 3000 for c in corr): corr.append(dict(mid=mid, load=f, a=int(la), b=int(lb)))
    if len(corr) == 4: break
scen = {"baseline": BASE}
for L in (1, 2, 3): scen[f"Metro line {L} down"] = cut(BASE, lambda a, b, p: False, keep=lambda p, L=L: p["id"] != f"METRO_L{L}_shape0" and p["id"] != f"METRO_L{L}_shape1")
tah = xy(30.0444, 31.2357)
scen["Downtown metro trunk closed (1.2 km of Tahrir)"] = cut(BASE, lambda a, b, p: p["mode"] == "metro" and (np.hypot(*(sxy[a] - tah)) < 1200 or np.hypot(*(sxy[b] - tah)) < 1200))
meta = {"downtown": dict(lat=30.0444, lon=31.2357)}
for k, c in enumerate(corr):
    lat, lon = c["mid"][1] / ky, c["mid"][0] / kx
    nm = S[c["a"]]["n"]
    scen[f"Bus corridor {k+1} blocked (500 m around {nm[:28]})"] = cut(BASE, lambda a, b, p, c=c: p["mode"] == "bus" and (np.hypot(*(sxy[a] - c["mid"])) < 500 and np.hypot(*(sxy[b] - c["mid"])) < 500))
    meta[f"corr{k+1}"] = dict(lat=lat, lon=lon, load_dep_h=c["load"], name=nm)
# profiles
t = pd.read_csv("data/raw/gtfs_tfc/trips.txt"); accr = set(t[t.wheelchair_accessible == 1].route_id)
def stepfree(net): return cut(net, lambda a, b, p: False, keep=lambda p: p["mode"] == "metro" or p["route"] in accr)
PROFILES = {"general": dict(f=lambda n: n, walk=1.25, acc=800, xf=400), "step_free": dict(f=stepfree, walk=1.25, acc=800, xf=400), "slow_walker": dict(f=lambda n: n, walk=0.9, acc=400, xf=250)}
P = pd.read_parquet("data/processed/cells.parquet"); pop = P["pop"].values
cxy = np.c_[P.lon * kx, P.lat * ky]; cell_stop = tree.query(cxy)[1]; dmin = tree.query(cxy)[0]
rng = np.random.default_rng(5); org = rng.choice(P.index[P["pop"] >= 800].values, 1200, replace=False)
res = {}; per_cell = {}
import os
CELLS_ONLY = bool(os.environ.get("CELLS_ONLY"))
for pname, prof in PROFILES.items():
    if CELLS_ONLY and pname != "general": continue
    for sname, raw in scen.items():
        nraw = prof["f"](raw); net = router.Net(raw=nraw, walk_ms=prof["walk"], max_xfer=prof["xf"])
        dest_walk = dmin * 1.3 / prof["walk"]; reach = np.zeros(len(org))
        for n, ci in enumerate(org):
            o = net.access(P.lat[ci], P.lon[ci], prof["acc"])
            if not o: continue
            tau, par = net.run(o, 8 * 3600); best = np.min(np.vstack(tau), axis=0)
            reach[n] = pop[(best[cell_stop] + dest_walk - 8 * 3600 <= 2700) & (dest_walk <= prof["acc"] * 1.3 / prof["walk"])].sum()
        per_cell[(pname, sname)] = reach; print(pname, sname, round(np.average(reach, weights=pop[org])), flush=True)
base_by = {p: per_cell[(p, "baseline")] for p in PROFILES if (p, "baseline") in per_cell}; w = pop[org]
out = {"meta": meta, "n_origin_cells": len(org), "origin_pop": float(w.sum()), "table": []}
for (pname, sname), r in per_cell.items():
    b = base_by[pname]; loss = b - r; connected = b > 0
    out["table"].append(dict(profile=pname, scenario=sname, mean_reach=float(np.average(r, weights=w)), base_mean_reach=float(np.average(b, weights=w)),
        pct_loss=float(100 * (1 - np.average(r, weights=w) / max(np.average(b, weights=w), 1))), share_pop_losing_gt10pct=float(w[connected & (loss > 0.1 * b)].sum() / max(w[connected].sum(), 1)),
        share_pop_losing_gt50pct=float(w[connected & (loss > 0.5 * b)].sum() / max(w[connected].sum(), 1)), pop_losing_gt10pct=float(w[connected & (loss > 0.1 * b)].sum())))
if not CELLS_ONLY: json.dump(out, open("data/processed/disruption.json", "w"), indent=1)
cells = pd.DataFrame(dict(lat=P.lat.values[org], lon=P.lon.values[org], pop=w, base=base_by["general"]))
KEYS = ["baseline", "m1", "m2", "m3", "trunk", "b1", "b2", "b3", "b4"]
for k, sname in zip(KEYS, scen):
    if sname != "baseline": cells["loss_" + k] = base_by["general"] - per_cell[("general", sname)]
cells.to_parquet("data/processed/disruption_cells.parquet")
if CELLS_ONLY: sys.exit(0)
print(pd.DataFrame(out["table"]).round(3).to_string())
