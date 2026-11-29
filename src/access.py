"""Per-cell accessibility: stop distance, service frequency, 45-min transit reach (RAPTOR), desert score."""
import sys, json, numpy as np, pandas as pd
from scipy.spatial import cKDTree
sys.path.insert(0, "src"); import router
net = router.Net(); P = pd.read_parquet("data/processed/popgrid.parquet")
kx = net.kx * 1000; ky = 110.57 * 1000
cxy = np.c_[P.lon * kx, P.lat * ky]; P["x"], P["y"] = cxy[:, 0], cxy[:, 1]
# peak (08:00 window) departures/hour per stop, split by mode
tph = np.zeros(len(net.stops)); tph_metro = np.zeros(len(net.stops)); anyline = np.zeros(len(net.stops))
for p in net.pats:
    w = [w for w in p["wins"] if w["s"] == 28800][0]; f = 3600 / w["h"]
    for s in p["stops"][:-1]:
        tph[s] += f
        if p["mode"] == "metro": tph_metro[s] += f
tree = net.tree
dmin, imin = tree.query(cxy); P["d_nearest_m"] = dmin
for r in (400, 800):
    P[f"n_stops_{r}"] = [len(x) for x in tree.query_ball_point(cxy, r)]
# frequency within 800 m (sum of departures/h at stops within 800 m, discounted by distance) 
near = tree.query_ball_point(cxy, 800)
P["tph_800"] = [float(tph[i].sum()) if len(i) else 0.0 for i in map(np.array, near)]
P["tph_400"] = [float(tph[np.array(i)].sum()) if len(i) else 0.0 for i in tree.query_ball_point(cxy, 400)]
# access score 0..100: 50% proximity (linear decay 0..800 m), 50% frequency (saturating, 60 deps/h within 400 m = full)
prox = np.clip(1 - P.d_nearest_m / 800, 0, 1); fr = np.clip(P.tph_400 / 60, 0, 1)
P["access_score"] = 100 * (0.5 * prox + 0.5 * fr)
P["desert_score"] = 100 - P.access_score
# 45-min transit reach at 08:00 from every cell with pop>=800 (RAPTOR one-to-all), destinations = population (and POIs later)
cells = P[P["pop"] >= 800].index
print("origins", len(cells), "of", len(P))
reach = pd.Series(np.nan, index=P.index)
# destination weights: each cell assigned nearest stop; reach = pop of cells whose best (stop arrival + walk) <= 45 min
dest_walk = np.minimum(dmin * 1.3 / 1.25, 1e9)
cell_pop = P["pop"].values; cell_stop = imin
for n, ci in enumerate(cells):
    o = net.access(P.lat[ci], P.lon[ci])
    if not o: reach[ci] = 0.0; continue
    tau, par = net.run(o, 8 * 3600)
    best = np.min(np.vstack(tau), axis=0)
    # walk-only reach of the cell's own neighbourhood is excluded for simplicity: only transit-connected cells count
    tt = best[cell_stop] + dest_walk - 8 * 3600
    reach[ci] = cell_pop[(tt <= 45 * 60)].sum()
    if n % 500 == 0: print(n, flush=True)
P["reach45_pop"] = reach
P.drop(columns=["x", "y"]).to_parquet("data/processed/cells.parquet"); print(P[["access_score", "reach45_pop"]].describe())
