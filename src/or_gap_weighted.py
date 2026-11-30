"""OR extension: max-coverage stop siting (MILP, HiGHS) with (A) population demand vs (B) gap-weighted demand
(population x district transit-vs-car penalty from the Kigali-style gap analysis) and (C) disruption-resilience weight.
Reports the price of fairness: how much plain coverage is given up to target the districts where transit loses most.
usage: or_gap_weighted.py [cells.parquet with lat, lon, pop, district, n_stops_400] [tag]"""
import sys, json, time, numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.spatial import cKDTree
CELLS = sys.argv[1] if len(sys.argv) > 1 else "data/processed/cells.parquet"; TAG = sys.argv[2] if len(sys.argv) > 2 else "worldpop"
P = pd.read_parquet(CELLS)
if "district" not in P:
    import geopandas as gpd
    adm = gpd.read_file("data/raw/adm/egy_adm2.geojson")[["shapeName", "geometry"]].dissolve("shapeName", as_index=False)
    g = gpd.GeoDataFrame(P, geometry=gpd.points_from_xy(P.lon, P.lat), crs=4326)
    P["district"] = gpd.sjoin(g, adm, how="left", predicate="within").shapeName.groupby(level=0).first().reindex(P.index).values
Dg = pd.read_parquet("data/processed/gap/gap_analysis_base.parquet").groupby("odist").agg(n=("gap_min", "size"), gap=("gap_min", "median"), unr=("gap_min", lambda s: s.isna().mean()))
Dg = Dg[Dg.n >= 25]; med = Dg.gap.median()
w_gap = P.district.map(lambda d: float(np.clip((Dg.gap.get(d, med) + 40 * Dg.unr.get(d, Dg.unr.mean())) / (med + 40 * Dg.unr.mean()), 0.5, 2.0)))
w_gap = w_gap.fillna(1.0)
kx = 111.32 * np.cos(np.radians(30.05)) * 1000; ky = 110.57 * 1000; xy = np.c_[P.lon * kx, P.lat * ky]; pop = P["pop"].values
U = np.nonzero((P.n_stops_400 == 0) & (P["pop"] >= 50))[0]; cand = U[pop[U] >= 400]; tU = cKDTree(xy[U]); cover = tU.query_ball_point(xy[cand], 400)
nj, nu = len(cand), len(U); rows = np.concatenate([np.full(len(c), j) for j, c in enumerate(cover)]); cols = np.concatenate([np.array(c, dtype=int) for c in cover])
A = sp.csr_matrix((np.ones(len(rows)), (cols, rows)), shape=(nu, nj))
def solve(w, p):
    cons = [LinearConstraint(sp.hstack([-A, sp.identity(nu)]).tocsr(), -np.inf, 0), LinearConstraint(sp.hstack([sp.csr_matrix(np.ones((1, nj))), sp.csr_matrix((1, nu))]), 0, p)]
    r = milp(np.concatenate([np.zeros(nj), -w[U]]), constraints=cons, integrality=np.concatenate([np.ones(nj), np.zeros(nu)]), bounds=Bounds(0, 1), options={"time_limit": 120, "mip_rel_gap": 0.002})
    return np.round(r.x[:nj]).astype(int)
def covered(sel, w): z = (A @ sel) > 0; return float(w[U][z].sum())
out = {"tag": TAG, "cells": CELLS, "n_candidates": int(nj), "weights": "gap weight = clip((district median gap + 40 x unreachable share) / city value, 0.5, 2.0); districts with <25 survey trips get the city value", "runs": []}
for p in (50, 150, 400):
    ya, yb = solve(pop, p), solve(pop * w_gap.values, p)
    out["runs"].append(dict(p=p, pop_obj=dict(pop_covered_A=covered(ya, pop), pop_covered_B=covered(yb, pop)), gapweighted_obj=dict(w_covered_A=covered(ya, pop * w_gap.values), w_covered_B=covered(yb, pop * w_gap.values)),
        price_of_targeting_pct=float(100 * (1 - covered(yb, pop) / covered(ya, pop))), gain_targeted_pct=float(100 * (covered(yb, pop * w_gap.values) / covered(ya, pop * w_gap.values) - 1)), overlap_sites=int((ya * yb).sum()),
        mean_gapweight_selected_A=float(np.average(w_gap.values[cand][ya == 1])), mean_gapweight_selected_B=float(np.average(w_gap.values[cand][yb == 1]))))
    print(out["runs"][-1], flush=True)
json.dump(out, open(f"data/processed/or_gap_weighted_{TAG}.json", "w"), indent=1)
