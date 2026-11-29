"""Network structure: stop hubs, route-transfer graph, redundancy (route overlap)."""
import sys, json, numpy as np, pandas as pd, networkx as nx
sys.path.insert(0, "src"); import router
net = router.Net(); pats = net.pats
# stop clusters: connect stops within 150 m (same physical interchange) via union-find
tree = net.tree; N = len(net.stops); par = list(range(N))
def f(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
for i, j in tree.query_pairs(150 / 1.0): par[f(i)] = f(j)
cl = np.array([f(i) for i in range(N)])
print("stops", N, "clusters(150m)", len(set(cl)))
routes_at = {}
for p in pats:
    for s in set(p["stops"]): routes_at.setdefault(cl[s], set()).add(p["route"])
hub = pd.DataFrame([{"cluster": c, "n_routes": len(r)} for c, r in routes_at.items()]).sort_values("n_routes", ascending=False)
names = {}
for i, c in enumerate(cl): names.setdefault(c, net.stops[i]["n"])
hub["name"] = hub.cluster.map(names); hub["lat"] = hub.cluster.map(lambda c: float(np.mean([net.lat[i] for i in np.nonzero(cl == c)[0]]))); hub["lon"] = hub.cluster.map(lambda c: float(np.mean([net.lon[i] for i in np.nonzero(cl == c)[0]])))
# route graph: routes linked if they share a cluster
G = nx.Graph(); rl = {p["route"] for p in pats}; G.add_nodes_from(rl)
for c, rs in routes_at.items():
    rs = list(rs)
    if len(rs) > 60: rs = rs[:0]  # skip mega hubs? keep separate stat below
    for a in range(len(rs)):
        for b in range(a + 1, len(rs)): G.add_edge(rs[a], rs[b])
comps = sorted(nx.connected_components(G), key=len, reverse=True)
# redundancy: for each route pattern, share of its clusters also served by another route with >=3 other routes
cl_routes = {c: len(r) for c, r in routes_at.items()}
red = []
for p in pats:
    cs = [cl[s] for s in p["stops"]]; red.append(np.mean([cl_routes[c] >= 4 for c in cs]))
# pairwise overlap (Jaccard on clusters) within same direction: potential duplicates
sets = [(p["id"], p["route"], p["agency"], set(cl[p["stops"]])) for p in pats if p["mode"] == "bus"]
inv = {}
for k, (_, _, _, s) in enumerate(sets):
    for c in s: inv.setdefault(c, []).append(k)
dup = 0; pairs = set()
for c, ks in inv.items():
    if len(ks) > 80: continue
    for a in ks:
        for b in ks:
            if a < b: pairs.add((a, b))
nd = []
for a, b in pairs:
    A, B = sets[a][3], sets[b][3]; j = len(A & B) / len(A | B)
    if j >= 0.7 and sets[a][1] != sets[b][1]: nd.append((sets[a][0], sets[b][0], j))
dupr = {x for a, b, _ in nd for x in (a, b)}
out = {"stops": N, "stop_clusters_150m": int(len(set(cl))), "routes": len(rl), "patterns": len(pats),
       "route_graph_components": len(comps), "largest_component_routes": len(comps[0]), "isolated_routes": int(sum(1 for c in comps if len(c) == 1)),
       "route_graph_density": nx.density(G), "mean_transfer_options_per_route": float(np.mean([d for _, d in G.degree()])),
       "pattern_pairs_with_jaccard>=0.7_different_route": len(nd), "patterns_in_such_pairs": len(dupr), "share_patterns_in_duplicate_pairs": len(dupr) / len(sets),
       "mean_share_of_stops_on_trunks(>=4 routes)": float(np.mean(red)), "top_hubs": hub.head(15).to_dict("records")}
json.dump(out, open("data/processed/netmetrics.json", "w"), indent=1, default=float); print(json.dumps({k: v for k, v in out.items() if k != "top_hubs"}, indent=1)); print(hub.head(8))
