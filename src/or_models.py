"""Operations-research models. See docs/OR_MODEL.md for formulations.
1 MCLP stop placement (MILP, HiGHS) vs greedy and naive; 2 route rationalisation (MILP set-cover with frequency retention);
3 fleet/frequency allocation (square-root rule, convex, vs current); 4 Dijkstra-on-time-expanded-graph cross-check of RAPTOR."""
import sys, json, time, heapq, numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import milp, LinearConstraint, Bounds, minimize
from scipy.spatial import cKDTree
sys.path.insert(0, "src"); import router
import os
ONLY4 = bool(os.environ.get("ONLY4"))
out = json.load(open("data/processed/or_results.json")) if ONLY4 else {}
P = pd.read_parquet("data/processed/cells.parquet"); net = router.Net()
kx = net.kx * 1000; ky = 110.57 * 1000; xy = np.c_[P.lon * kx, P.lat * ky]

if not ONLY4:
    # ---------- 1. MCLP: place p new stops to maximise newly covered population within 400 m
    U = np.nonzero((P.n_stops_400 == 0) & (P["pop"] >= 50))[0]; pop = P["pop"].values
    tU = cKDTree(xy[U]); cand = U[P["pop"].values[U] >= 400]
    cover = tU.query_ball_point(xy[cand], 400)  # candidate j -> indices into U
    def solve_mclp(p, tl=120):
        nj, nu = len(cand), len(U)
        rows = np.concatenate([np.full(len(c), j) for j, c in enumerate(cover)]); cols = np.concatenate([np.array(c, dtype=int) for c in cover])
        # z_i <= sum_j a_ij y_j  =>  z_i - sum a_ij y_j <= 0
        A = sp.csr_matrix((np.ones(len(rows)), (cols, rows)), shape=(nu, nj))
        Aall = sp.hstack([-A, sp.identity(nu)]).tocsr()
        cons = [LinearConstraint(Aall, -np.inf, 0), LinearConstraint(sp.hstack([sp.csr_matrix(np.ones((1, nj))), sp.csr_matrix((1, nu))]), 0, p)]
        c = np.concatenate([np.zeros(nj), -pop[U]])
        t = time.time(); r = milp(c, constraints=cons, integrality=np.concatenate([np.ones(nj), np.zeros(nu)]), bounds=Bounds(0, 1), options={"time_limit": tl, "mip_rel_gap": 0.005})
        return r, time.time() - t, A
    def greedy(p, A):
        covered = np.zeros(len(U), bool); chosen = []; w = pop[U]
        for _ in range(p):
            gain = np.asarray(A.T.dot(w * ~covered)).ravel(); j = int(gain.argmax()); chosen.append(j); covered |= np.asarray(A[:, j].todense()).ravel() > 0
        return w[covered].sum()
    rng = np.random.default_rng(0)
    mclp = []
    tot_unc = float(pop[U].sum()); allpop = float(pop.sum())
    for p in (50, 150, 400):
        r, dt, A = solve_mclp(p)
        mil = float(-r.fun) if r.x is not None else np.nan; g = float(greedy(p, A))
        ch = rng.choice(len(cand), p, replace=False); cov = np.zeros(len(U), bool)
        for j in ch: cov[cover[j]] = True
        naive = float(pop[U][cov].sum())
        mclp.append({"p_new_stops": p, "milp_pop_covered": mil, "greedy_pop_covered": g, "random_pop_covered": naive, "mip_gap": float(getattr(r, "mip_gap", np.nan)), "solve_s": round(dt, 1), "status": r.message[:60]})
        print(mclp[-1], flush=True)
    out["mclp"] = {"uncovered_pop_in_candidate_universe": tot_unc, "total_pop": allpop, "candidates": int(len(cand)), "demand_cells": int(len(U)), "runs": mclp}

    # ---------- 2. Route rationalisation: min fleet s.t. every stop-cluster keeps >= rho of its peak departures/h (and >=1 pattern)
    tree = net.tree; N = len(net.stops); par = list(range(N))
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for i, j in tree.query_pairs(150.0): par[f(i)] = f(j)
    cl = np.array([f(i) for i in range(N)]); ucl = {c: k for k, c in enumerate(sorted(set(cl)))}
    bus = [(i, p) for i, p in enumerate(net.pats) if p["mode"] == "bus"]
    fleet, tph = [], []
    for i, p in bus:
        w = [w for w in p["wins"] if w["s"] == 28800][0]; fleet.append(2 * w["arr"][-1] / w["h"]); tph.append(3600 / w["h"])  # vehicles needed = round trip / headway
    fleet = np.array(fleet); tph = np.array(tph)
    orig = np.zeros(len(ucl)); M = sp.lil_matrix((len(ucl), len(bus)))
    for k, (i, p) in enumerate(bus):
        for c in set(cl[p["stops"][:-1]]): M[ucl[c], k] = tph[k]; orig[ucl[c]] += tph[k]
    M = M.tocsr(); rat = []
    for rho in (0.3, 0.5, 0.7):
        req = np.minimum(rho * orig, 12.0)  # cap: never require more than 12 dep/h (one per 5 min)
        req = np.where(orig > 0, np.maximum(req, np.minimum(orig, 1.0)), 0)
        t = time.time(); r = milp(fleet, constraints=LinearConstraint(M, req, np.inf), integrality=np.ones(len(bus)), bounds=Bounds(0, 1), options={"time_limit": 120, "mip_rel_gap": 0.01})
        keep = r.x > 0.5; dt = time.time() - t
        # naive baseline: drop lowest-frequency patterns first until a stop would lose all service (greedy by fleet/freq)
        order = np.argsort(-fleet / tph); kn = np.ones(len(bus), bool)
        for k in order:
            kn[k] = False
            if np.any(M[:, kn].sum(axis=1).A.ravel() < req - 1e-9): kn[k] = True
        rat.append({"retention_rho": rho, "patterns_total": len(bus), "patterns_kept_milp": int(keep.sum()), "fleet_before": float(fleet.sum()), "fleet_after_milp": float(fleet[keep].sum()),
                    "fleet_after_greedy": float(fleet[kn].sum()), "patterns_kept_greedy": int(kn.sum()), "mip_gap": float(getattr(r, "mip_gap", np.nan)), "solve_s": round(dt, 1)})
        print(rat[-1], flush=True)
    out["rationalisation"] = rat

    # ---------- 3. Frequency allocation: minimise demand-weighted expected wait s.t. fleet budget (square-root rule), vs current
    Pc = P[P["pop"] >= 50]; cxy = np.c_[Pc.lon * kx, Pc.lat * ky]; d, near = tree.query(cxy, distance_upper_bound=800)
    dem = np.zeros(len(bus)); pos_of = {pi: k for k, (pi, p) in enumerate(bus)}
    for pcell, s, dist in zip(Pc["pop"].values, near, d):
        if not np.isfinite(dist) or s >= N: continue
        ks = [pos_of[pi] for pi, pos in net.sp.get(int(s), ()) if pi in pos_of]
        for k in ks: dem[k] += pcell / len(ks)
    cyc = np.array([2 * [w for w in p["wins"] if w["s"] == 28800][0]["arr"][-1] / 3600 for _, p in bus])  # round trip hours
    B = float(fleet.sum()); keep = dem > 0
    # min sum dem_p/(2 f_p) s.t. sum f_p*cyc_p = B, f_p>=1/60 per min, <=60/h : sqrt rule f = lam*sqrt(dem/cyc)
    fmin, fmax = 1 / 1.0, 120.0
    def alloc(B):
        lo, hi = 1e-6, 1e3
        for _ in range(80):
            lam = (lo * hi) ** .5; f = np.clip(lam * np.sqrt(dem[keep] / cyc[keep]), 0.5, fmax)
            if (f * cyc[keep]).sum() > B - (cyc[~keep] * tph[~keep]).sum(): hi = lam
            else: lo = lam
        return f
    fo = alloc(B); cur = tph[keep]
    wait = lambda f: float((dem[keep] / (2 * f)).sum() * 60 / dem[keep].sum())  # pop-weighted mean wait, minutes
    out["frequency_allocation"] = {"fleet_budget_vehicles": B, "patterns_with_demand": int(keep.sum()), "mean_wait_min_current": wait(cur), "mean_wait_min_optimised": wait(fo), "improvement_pct": 100 * (1 - wait(fo) / wait(cur)),
        "fleet_used_current": float((cur * cyc[keep]).sum()), "fleet_used_optimised": float((fo * cyc[keep]).sum()), "note": "demand proxy = residents within 800 m of a stop, split equally among patterns at that stop; lower bound 0.5 dep/h, upper 120"}
    print(out["frequency_allocation"], flush=True)


# ---------- 4. Cross-check RAPTOR with Dijkstra on a time-dependent (frequency) graph, unlimited transfers
def dijkstra(o, dest, t0):
    oa = net.access(*o); da = dict(net.access(*dest)); INF = 1e12; dist = {}; pq = []
    def push(key, t): 
        if t < dist.get(key, INF): dist[key] = t; heapq.heappush(pq, (t, key))
    for s, w in oa: push(("S", s, 0), t0 + w)
    best = INF
    while pq:
        t, key = heapq.heappop(pq)
        if t > dist.get(key, INF) or t >= best: continue
        if key[0] == "S":
            _, s, byw = key
            if s in da: best = min(best, t + da[s])
            for pi, pos in net.sp.get(s, ()):
                p = net.pats[pi]; w = net.window(p, t)
                if w is None or pos == len(p["stops"]) - 1: continue
                wi = p["wins"].index(w); push(("R", pi, pos, wi, round(t + min(w["h"] / 2, 1800) - w["dep"][pos], 3)), t + min(w["h"] / 2, 1800))
            if not byw: continue
        elif key[0] == "R":
            _, pi, pos, wi, X = key; p = net.pats[pi]; w = p["wins"][wi]; s = p["stops"][pos]; ta = X + w["arr"][pos]
            if pos > 0: push(("A", s), ta)  # alight (ride arrival)
            if pos + 1 < len(p["stops"]): push(("R", pi, pos + 1, wi, X), X + w["arr"][pos + 1])
            continue
        if key[0] == "A":
            s = key[1]; push(("S", s, 0), t)
            for j, wt in net.xfer[s]: push(("S", j, 1), t + wt)
    return best - t0
def raptor_best(o, d, t0, K=4):
    oa, da = net.access(*o), net.access(*d)
    tau, _ = net.run(oa, t0, kmax=K); b = min(tau[k][s] + w for k in range(K + 1) for s, w in da)
    return (b - t0) if b < 1e11 else None
cases = json.load(open("tests/parity_cases.json")); res = []
t_r = t_d = 0
for c in cases:
    if "err" in c: continue
    t = time.time(); a = raptor_best(c["o"], c["d"], c["t"]); t_r += time.time() - t
    a8 = raptor_best(c["o"], c["d"], c["t"], 8)
    t = time.time(); b = dijkstra(c["o"], c["d"], c["t"]); t_d += time.time() - t
    res.append((a, b, a8))
res = [(a, b, a8) for a, b, a8 in res if a is not None]; diff = np.array([a - b for a, b, _ in res]); diff8 = np.array([a8 - b for _, b, a8 in res])
out["raptor_vs_dijkstra"] = {"pairs": len(res), "raptor_ms_per_query": 1000 * t_r / len(res), "dijkstra_ms_per_query": 1000 * t_d / len(res), "identical_pct": float(100 * np.mean(np.abs(diff) < 1)),
    "raptor_slower_than_dijkstra_pct": float(100 * np.mean(diff > 1)), "max_raptor_excess_min": float(diff.max() / 60), "raptor_K8_identical_pct": float(100 * np.mean(np.abs(diff8) < 1)), "raptor_K8_max_excess_min": float(diff8.max() / 60), "raptor_K8_min_diff_min": float(diff8.min() / 60), "note": "Dijkstra allows unlimited transfers, RAPTOR is capped at 4 boardings; walk only after a ride in both"}
print(out["raptor_vs_dijkstra"])
json.dump(out, open("data/processed/or_results.json", "w"), indent=1, default=float)
