"""Transit-vs-car gap on TfC OD trips (Kigali / APP_183 method). usage: gap_analyze.py routed.parquet tag. Routing output (gap_run.py) and analysis output (gap_analysis_<tag>.parquet) are different files."""
import sys, json, numpy as np, pandas as pd, geopandas as gpd
RT = sys.argv[1] if len(sys.argv) > 1 else "data/processed/gap/gap_trips_base.parquet"; TAG = sys.argv[2] if len(sys.argv) > 2 else "base"
rng = np.random.default_rng(9)
T = pd.read_parquet("data/raw/gap_trips.parquet"); C = pd.read_csv("data/processed/gap/tomtom_trip_car.csv")
# ---- car time model (log-log OLS: distance + hour bands), 5-fold CV, split-conformal 90%
def X(d):
    hb = pd.cut(d.hr, [5, 9, 15, 19, 24], labels=False).values
    return np.c_[np.ones(len(d)), np.log(d.euclid_km.values), *(hb == k for k in (1, 2, 3))].astype(float)
S = T.merge(C, on="tid"); y = np.log(S.time_s.values); ylen = np.log(S.len_m.values / 1000)
Xs = X(S); folds = np.array_split(rng.permutation(len(S)), 5); pred = np.zeros(len(S)); predl = np.zeros(len(S))
for f in folds:
    tr = np.setdiff1d(np.arange(len(S)), f); b = np.linalg.lstsq(Xs[tr], y[tr], rcond=None)[0]; pred[f] = Xs[f] @ b
    bl = np.linalg.lstsq(Xs[tr], ylen[tr], rcond=None)[0]; predl[f] = Xs[f] @ bl
res = y - pred; mape = float(100 * np.mean(np.abs(np.exp(pred) / np.exp(y) - 1))); q = float(np.quantile(np.abs(res), np.ceil((len(res) + 1) * 0.9) / len(res)))
cov = []
for _ in range(300):
    p = rng.permutation(len(res)); a, b_ = p[:len(p) // 2], p[len(p) // 2:]; qq = np.quantile(np.abs(res[a]), np.ceil((len(a) + 1) * .9) / len(a)); cov.append((np.abs(res[b_]) <= qq).mean())
b = np.linalg.lstsq(Xs, y, rcond=None)[0]; bl = np.linalg.lstsq(Xs, ylen, rcond=None)[0]
T["car_s"] = np.exp(X(T) @ b); T["car_km"] = np.exp(X(T) @ bl); T["car_lo"] = T.car_s * np.exp(-q); T["car_hi"] = T.car_s * np.exp(q)
carmodel = dict(n=len(S), cv_mape_pct=mape, cv_r2_log=float(1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()), conformal90_halfwidth_pct=float(100 * (np.exp(q) - 1)), conformal_cv_coverage=float(np.mean(cov)),
                median_tomtom_speed_kmh=float(np.median(S.len_m / S.time_s * 3.6)), circuity_road_vs_euclid=float(np.median(S.len_m / 1000 / S.euclid_km)))
T["mode"] = T["mode"].fillna("unknown"); T = T.merge(pd.read_parquet(RT), on="tid", how="inner")  # routed sample only
# ---- gap (transit door-to-door minus car drive time; drive-only is conservative for transit)
def v(name): return T[f"{name}_ok"].fillna(False).astype(bool)
SLN = T.SL800_ok.notna()
T["tr_min"] = np.where(v("K3"), T.K3_total / 60, np.nan); T["car_min"] = T.car_s / 60
T["gap_min"] = T.tr_min - T.car_min; T["ratio"] = T.tr_min / T.car_min
T["transfers"] = T.K3_boardings - 1
grp = lambda m: "transit-using" if any(k in m for k in ("microbus", "minibus", "bus", "metro")) and m not in ("private_bus",) else m
T["grp"] = T["mode"].map(grp)
fast = {"private_car": "car", "taxi": "taxi", "tuktuk": "tuktuk", "private_motorcycle": "motorcycle"}
# ---- sensitivity of candidate-stop policy (APP_183 style)
sens = {}
for k, lab in (("K1", "1 nearest stop each end (<=1500 m street)"), ("K3", "3 nearest"), ("K5", "5 nearest"), ("R800", "all stops <= 800 m street"), ("SL800", "all stops <= 800 m straight-line x1.3 (product)")):
    ok = v(k); sub = T[ok]
    if k == "SL800": ok = T.SL800_ok.dropna().astype(bool); sub = T.loc[ok.index][ok]
    sens[k] = dict(label=lab, share_feasible=float(ok.mean()), transfer_share=float((sub[f"{k}_boardings"] > 1).mean()), median_total_min=float(sub[f"{k}_total"].median() / 60), median_walk_min=float((sub[f"{k}_acc"] + sub[f"{k}_xfer_walk"] + sub[f"{k}_egr"]).median() / 60),
                   car_faster_share=float((sub[f"{k}_total"] / 60 > sub.car_min).mean()), median_boardings=float(sub[f"{k}_boardings"].median()))
for pen in (300, 600):
    ok = v(f"K3p{pen}"); sub = T[ok]; sens[f"K3p{pen}"] = dict(label=f"3 nearest, generalised time with {pen//60}-min transfer penalty", share_feasible=float(ok.mean()), transfer_share=float((sub[f"K3p{pen}_boardings"] > 1).mean()), car_faster_share=float((sub[f"K3p{pen}_total"] / 60 + (sub[f"K3p{pen}_boardings"] - 1) * pen / 60 > sub.car_min).mean()))
# ---- headline with bootstrap CIs
D = T[v("K3")].copy(); n = len(D)
def boot(f, B=500):
    vals = [f(D.iloc[rng.integers(0, n, n)]) for _ in range(B)]; return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))
head = dict(n_trips=len(T), n_routed_K3=n, share_unreachable_K3=float(1 - v("K3").mean()))
for nm, f in {"car_faster_share": lambda d: (d.tr_min > d.car_min).mean(), "median_gap_min": lambda d: (d.tr_min - d.car_min).median(), "median_ratio": lambda d: (d.tr_min / d.car_min).median(),
              "transfer_share": lambda d: (d.transfers > 0).mean(), "two_plus_transfers": lambda d: (d.transfers > 1).mean(), "median_wait_min": lambda d: d.K3_wait.median() / 60, "median_iv_min": lambda d: d.K3_iv.median() / 60,
              "median_access_walk_min": lambda d: d.K3_acc.median() / 60, "median_egress_min": lambda d: d.K3_egr.median() / 60, "median_fare": lambda d: d.K3_fare.median()}.items():
    head[nm] = dict(value=float(f(D)), ci95=boot(f))
# car-time uncertainty propagation: share where transit slower even if car is at the slow end of its 90% interval
head["car_faster_even_if_car_slow_end"] = float((D.tr_min > D.car_hi / 60).mean()); head["car_faster_if_car_fast_end"] = float((D.tr_min > D.car_lo / 60).mean())
comp = {k: float(D[f"K3_{k}"].median() / 60) for k in ("acc", "xfer_walk", "wait", "iv", "egr")}; comp_mean = {k: float(D[f"K3_{k}"].mean() / 60) for k in ("acc", "xfer_walk", "wait", "iv", "egr")}
# ---- bounds: expected-wait model is pessimistic when parallel routes overlap (no common-lines pooling)
bounds = {}
for lab, f in (("waits_halved", 0.5), ("zero_wait_perfect_connections", 0.0)):
    tm = (D.K3_total - (1 - f) * D.K3_wait) / 60; bounds[lab] = dict(car_faster_share=float((tm > D.car_min).mean()), median_gap_min=float((tm - D.car_min).median()), median_ratio=float((tm / D.car_min).median()))
tm = (D.K3_total - D.K3_wait) / 60; bounds["zero_wait_and_car_at_slow_end"] = dict(car_faster_share=float((tm > D.car_hi / 60).mean()))
bounds["zero_wait_and_car_plus5min_parking"] = dict(car_faster_share=float((tm > D.car_min + 5).mean()), median_gap_min=float((tm - D.car_min - 5).median()))
# ---- price of fast access
# Taxi: Cairo white-taxi meter tariff of March 2026 as reported by Masrawy on 3 Nov 2026 (15 EGP flag-fall incl. the first km, 4 EGP per further km).
#   A report from the day of the decision (Shbabbek, 10 Mar 2026) gives 13.5 EGP + 3 EGP/km: the two disagree, so the second is a sensitivity.
#   Waiting charges are left out, so this is a lower bound; the same article quotes ride-hailing apps at 74-110 EGP for a 7 km trip
#   that costs 39 EGP on the meter (x1.9-2.8), reported below as the 'taxi_at_ridehail_quote' sensitivity (x2.05 = Uber / InDrive 80 EGP).
# Tuk-tuk, motorcycle, private car: NO tariff or price list exists; ASSUMED as before (multiples of a 2019 ride-hail card scaled x2.6; 3 EGP/km).
EG = 2.6; RIDEHAIL_OVER_METER = 80 / 39
def taxi_meter(km): return 15.0 + 4.0 * max(0.0, km - 1.0)
def taxi_meter_alt(km): return 13.5 + 3.0 * max(0.0, km - 1.0)  # the same March 2026 tariff as reported by Shbabbek on 10 Mar 2026 (plus 30 EGP per waiting hour, not charged here)
def alt_cost(r, taxi_mult=1.0, meter=taxi_meter):
    km, mn = r.car_km, r.car_min
    legacy = max(EG * 12, EG * (7.25 + 2.70 * km + 0.40 * mn))
    return {"car": 3.0 * km, "taxi": meter(km) * taxi_mult, "tuktuk": 0.55 * legacy, "motorcycle": 0.45 * legacy}[fast[r["mode"]]]
F = D[D["mode"].isin(fast)].copy()
F["alt_min"] = F.car_min * np.where(F["mode"] == "private_motorcycle", 0.85, 1.0); F["alt_cost"] = F.apply(alt_cost, axis=1)
F["saved"] = F.tr_min - F.alt_min; F["extra"] = F.alt_cost - F.K3_fare; G = F[(F.saved > 0) & (F.extra > 0)].copy(); G["pfa"] = G.extra / G.saved
inc = {"0-2000": 1000, "2001-4000": 3000, "4001-6000": 5000, "6001-8000": 7000, "8001-10000": 9000}
def vot(s):
    s = str(s).replace(" ", "")
    for k, vv in inc.items():
        if k == s: return vv / (22 * 8) * 0.5
    try: return float(s.replace(">", "").replace("+", "").split("-")[0]) / (22 * 8) * 0.5
    except Exception: return np.nan
G["vot"] = G.income.map(vot)
pfa = dict(n_fast_mode_trips=len(F), n_faster_and_costlier=len(G), share_alt_faster=float((F.saved > 0).mean()),
           median_egp_per_min_saved=float(G.pfa.median()), p25=float(G.pfa.quantile(.25)), p75=float(G.pfa.quantile(.75)), median_minutes_saved=float(G.saved.median()), median_extra_egp=float(G.extra.median()),
           median_by_mode={m: float(G[G["mode"] == m].pfa.median()) for m in fast if (G["mode"] == m).any()}, n_by_mode={m: int((G["mode"] == m).sum()) for m in fast},
           share_price_below_rider_vot=float((G.pfa <= G.vot).mean()) if G.vot.notna().any() else None, ci95_median=None,
           sensitivity={"cost_x0.6": float((G.pfa * 0.6).median()), "cost_x1.4": float((G.pfa * 1.4).median())},
           assumptions="Transit fare: official flat fares for CTA bus (13 EGP) and mass-transit minibus (19 EGP), official metro tiers, MODELLED microbus fare. Taxi: Cairo white-taxi meter tariff of March 2026 as reported by Masrawy on 3 Nov 2026 (15 EGP incl. first km + 4 EGP/km), waiting charges excluded (lower bound); another report of the same tariff gives 13.5 + 3 EGP/km (sensitivity). ASSUMED, no tariff exists: tuk-tuk 0.55x and motorcycle 0.45x a 2019 ride-hail card scaled x2.6; private car 3 EGP/km running cost; motorcycle time 0.85x car. Alternative time = TomTom-modelled car time. Value of time = 50% of rider hourly income from the band midpoint.")
F2 = F.copy(); F2["alt_cost"] = F2.apply(lambda r: alt_cost(r, RIDEHAIL_OVER_METER), axis=1); F2["extra"] = F2.alt_cost - F2.K3_fare; G2 = F2[(F2.saved > 0) & (F2.extra > 0)]
pfa["sensitivity"]["taxi_at_ridehail_quote"] = dict(median_all=float((G2.extra / G2.saved).median()), median_taxi=float((G2.extra / G2.saved)[G2["mode"] == "taxi"].median()))
F3 = F.copy(); F3["alt_cost"] = F3.apply(lambda r: alt_cost(r, 1.0, taxi_meter_alt), axis=1); F3["extra"] = F3.alt_cost - F3.K3_fare; G3 = F3[(F3.saved > 0) & (F3.extra > 0)]
pfa["sensitivity"]["taxi_tariff_other_report"] = dict(median_all=float((G3.extra / G3.saved).median()), median_taxi=float((G3.extra / G3.saved)[G3["mode"] == "taxi"].median()))
bs = [G.iloc[rng.integers(0, len(G), len(G))].pfa.median() for _ in range(400)]; pfa["ci95_median"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
# ---- by distance band, by observed mode group, by hour
T["band"] = pd.cut(T.euclid_km, [0, 3, 6, 10, 20, 60], labels=["<3", "3-6", "6-10", "10-20", ">20"])
def summ(d): 
    ok = d.tr_min.notna(); return dict(n=int(len(d)), reachable=float(ok.mean()), car_faster=float((d.tr_min[ok] > d.car_min[ok]).mean()) if ok.any() else None, median_gap=float(d.gap_min.median()) if ok.any() else None, median_ratio=float(d.ratio.median()) if ok.any() else None, transfer_share=float((d.transfers[ok] > 0).mean()) if ok.any() else None)
by = {"distance_km": {str(k): summ(g) for k, g in T.groupby("band", observed=True)}, "observed_mode": {str(k): summ(g) for k, g in T.groupby("grp") if len(g) >= 80}, "hour": {int(k): summ(g) for k, g in T.groupby("hr")}}
# ---- spatial: origin district, OD corridor, origin hex
adm = gpd.read_file("data/raw/adm/egy_adm2.geojson"); adm = adm[adm.intersects(gpd.GeoSeries.from_xy([31.2], [30.05], crs=4326).buffer(0.6).iloc[0])][["shapeName", "geometry"]].dissolve("shapeName", as_index=False)
def tag(lat, lon, nm):
    g = gpd.GeoDataFrame({"i": np.arange(len(T))}, geometry=gpd.points_from_xy(T[lon], T[lat]), crs=4326); j = gpd.sjoin(g, adm, how="left", predicate="within").drop_duplicates("i").sort_values("i"); T[nm] = j.shapeName.values
tag("olat", "olon", "odist"); tag("dlat", "dlon", "ddist")
def dagg(g):
    ok = g.tr_min.notna(); return pd.Series(dict(n=len(g), unreachable=1 - ok.mean(), med_gap=g.gap_min.median(), med_ratio=g.ratio.median(), car_faster=(g.tr_min[ok] > g.car_min[ok]).mean() if ok.any() else np.nan, transfers=(g.transfers[ok] > 0).mean() if ok.any() else np.nan, med_walk=((g.K3_acc + g.K3_egr + g.K3_xfer_walk) / 60).median()))
Dd = T.groupby("odist").apply(dagg, include_groups=False); Dd = Dd[Dd.n >= 25].sort_values("med_gap", ascending=False)
cent = adm.to_crs(32636).assign(geometry=lambda d: d.geometry.centroid).to_crs(4326).set_index("shapeName").geometry
OD = T.dropna(subset=["odist", "ddist"]); OD = OD[OD.odist != OD.ddist].groupby(["odist", "ddist"]).apply(dagg, include_groups=False).reset_index(); OD = OD[OD.n >= 15]
feats = []
for _, r in OD.iterrows():
    a, b2 = cent[r.odist], cent[r.ddist]
    feats.append({"type": "Feature", "properties": {"o": r.odist, "d": r.ddist, "n": int(r.n), "gap_min": None if np.isnan(r.med_gap) else round(r.med_gap, 1), "ratio": None if np.isnan(r.med_ratio) else round(r.med_ratio, 2), "unreach": round(r.unreachable, 2), "transfers": None if np.isnan(r.transfers) else round(r.transfers, 2)}, "geometry": {"type": "LineString", "coordinates": [[round(a.x, 4), round(a.y, 4)], [round(b2.x, 4), round(b2.y, 4)]]}})
json.dump({"type": "FeatureCollection", "features": feats}, open(f"data/processed/gap/gap_od_{TAG}.geojson", "w"))
dfe = []; Dg = adm.set_index("shapeName")
for nm, r in Dd.iterrows():
    gj = Dg.loc[nm].geometry.simplify(0.003).__geo_interface__
    dfe.append({"type": "Feature", "properties": {"name": nm, "n": int(r.n), "gap_min": None if np.isnan(r.med_gap) else round(r.med_gap, 1), "ratio": None if np.isnan(r.med_ratio) else round(r.med_ratio, 2), "unreach": round(r.unreachable, 2), "transfers": None if np.isnan(r.transfers) else round(r.transfers, 2), "walk_min": None if np.isnan(r.med_walk) else round(r.med_walk, 1)}, "geometry": gj})
json.dump({"type": "FeatureCollection", "features": dfe}, open(f"data/processed/gap/gap_districts_{TAG}.geojson", "w"))
out = dict(tag=TAG, headline=head, components_median_min=comp, bounds=bounds, components_mean_min=comp_mean, sensitivity=sens, car_model=carmodel, price_of_fast_access=pfa, breakdowns=by, worst_districts=Dd.head(8).round(2).reset_index().to_dict("records"), best_districts=Dd.tail(5).round(2).reset_index().to_dict("records"),
           caveats="Survey time = interview time used as departure-hour proxy; survey sample unweighted; transit times are modelled (no observed durations); car time from TomTom historic traffic (520-trip sample, log-log model).")
json.dump(out, open(f"data/processed/gap/gap_summary_{TAG}.json", "w"), indent=1, default=float)
T[["tid", "mode", "grp", "hr", "euclid_km", "odist", "ddist", "tr_min", "car_min", "gap_min", "ratio", "transfers", "K3_acc", "K3_wait", "K3_iv", "K3_xfer_walk", "K3_egr", "K3_fare", "car_lo", "car_hi"]].round(2).to_parquet(f"data/processed/gap/gap_analysis_{TAG}.parquet")
print(json.dumps({k: out[k] for k in ("headline", "bounds", "components_median_min", "sensitivity", "car_model", "price_of_fast_access")}, indent=1, default=float)); print(Dd.head(8).round(2).to_string())
