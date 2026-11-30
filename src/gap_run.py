"""Route every TfC OD trip with our RAPTOR at its survey hour under several access/egress policies (street-network walking).
Outputs per-trip table with decomposed door-to-door time. usage: gap_run.py [network.json] [out.parquet]"""
import sys, pickle, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "src"); import router
NETP = sys.argv[1] if len(sys.argv) > 1 else "data/processed/network.json"
NSAMP = int(sys.argv[3]) if len(sys.argv) > 3 else 4500; SLN = 1500  # trips (of the sample) that also get the slow straight-line policy
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/processed/gap/gap_trips_base.parquet"
import os; FAST = bool(os.environ.get("FAST")); WALK = 1.25
T = pd.read_parquet("data/raw/gap_trips.parquet"); ACC = pickle.load(open("data/raw/gap_access.pkl", "rb"))
net = None
IDX = np.sort(np.random.default_rng(2).choice(len(T), min(4500, len(T)), replace=False))
SUB = np.sort(np.random.default_rng(7).choice(IDX, NSAMP, replace=False)) if NSAMP < len(IDX) else IDX
SAMPLE_POS = {int(i): k for k, i in enumerate(np.random.default_rng(3).permutation(IDX))}
def init():
    global net; net = router.Net(NETP)
def pick(i, side, K=None, R=1500):
    s, m = ACC[(i, side)]; ok = m <= R; s, m = s[ok], m[ok]
    if K: o = np.argsort(m)[:K]; s, m = s[o], m[o]
    return [(int(a), float(b) / WALK) for a, b in zip(s, m)]
def decompose(j, t0, egress):
    t = t0; acc = xf = wait = iv = 0.0; first = True
    for l in j["legs"]:
        if l["type"] == "walk":
            t += l["sec"]
            if first: acc += l["sec"]
            else: xf += l["sec"]
        else:
            first = False; p = net.pats[l["pattern"]]; w = net.window(p, t)
            if w is None: continue
            wt = min(w["h"] / 2, router.MAX_WAIT); v = w["arr"][l["apos"]] - w["dep"][l["bpos"]]; wait += wt; iv += v; t += wt + v
    return dict(acc=acc, xfer_walk=xf, wait=wait, iv=iv, egr=egress)
def journey2(tau, par, k, dest, t0):
    """Like Net.journey, but (a) destination stops must be improved by a ride in round k (a shared origin/destination stop must not mask real rides),
    (b) back-tracking searches earlier rounds for the parent so the access walk is never lost."""
    bs, bt = None, 1e12
    for s, w in dest:
        if s in par[k] and tau[k][s] + w < bt: bt, bs = tau[k][s] + w, s
    if bs is None or bt >= 1e11: return None
    legs = []; s = bs; kk = k; guard = 0
    while guard < 60:
        guard += 1; pr = None
        while kk >= 0 and (pr := par[kk].get(s)) is None: kk -= 1
        if pr is None: break
        if pr[0] == "access": legs.append({"type": "walk", "to": s, "sec": pr[2]}); break
        if pr[0] == "walk": legs.append({"type": "walk", "from": pr[1], "to": s, "sec": pr[2]}); s = pr[1]; continue
        _, pi, bp, ap = pr; p = net.pats[pi]; legs.append({"type": "ride", "pattern": pi, "from": p["stops"][bp], "to": s, "bpos": bp, "apos": ap, "fare": net.leg_fare(p, bp, ap)})
        s = p["stops"][bp]; kk -= 1
    legs.reverse(); return {"k": k, "arrive": bt, "legs": legs, "fare": sum(l.get("fare", 0) for l in legs), "dest_stop": bs}
def plan(oa, da, t0, pen=0):
    if not oa or not da: return None
    tau, par = net.run(oa, t0); best = None
    for k in range(1, router.K + 1):
        j = journey2(tau, par, k, da, t0)
        if j and any(l["type"] == "ride" for l in j["legs"]):
            g = j["arrive"] + (k - 1) * pen
            if best is None or g < best[0]: best = (g, j)
    if best is None: return None
    j = best[1]; eg = dict(da)[j["dest_stop"]]; d = decompose(j, t0, eg); d.update(total=j["arrive"] - t0, boardings=j["k"], fare=j["fare"]); return d
def work(i):
    r = T.iloc[i]; t0 = max(r.hr * 3600 + 1800, 23400 + 60); t0 = min(t0, 82000); out = {}
    V = {"K1": (1, 1500), "K3": (3, 1500), "K5": (5, 1500), "R800": (None, 800)} if not FAST else {"K3": (3, 1500)}
    for name, (K, R) in V.items():
        d = plan(pick(i, "o", K, R), pick(i, "d", K, R), t0)
        out[name] = d
        if name == "K3" and not FAST:
            for pen in (300, 600): out[f"K3p{pen}"] = plan(pick(i, "o", K, R), pick(i, "d", K, R), t0, pen)
    if SAMPLE_POS[i] < SLN and not FAST:
        oa = net.access(r.olat, r.olon); da = net.access(r.dlat, r.dlon); out["SL800"] = plan(oa, da, t0)
    else: out["SL800"] = None
    return i, out
if __name__ == "__main__":
    with Pool(5, initializer=init) as P: res = dict(P.imap_unordered(work, [int(i) for i in SUB], chunksize=20))
    rows = []
    for i in [int(i) for i in SUB]:
        row = dict(tid=int(T.tid[i]))
        for v, d in res[i].items():
            if FAST and v == "SL800": continue
            if d is None: row[f"{v}_ok"] = False if (v != "SL800" or SAMPLE_POS[i] < SLN) else np.nan; continue
            row[f"{v}_ok"] = True
            for k, x in d.items(): row[f"{v}_{k}"] = x
        rows.append(row)
    R = pd.DataFrame(rows); R.to_parquet(OUT); print(R.filter(like="_ok").mean())
