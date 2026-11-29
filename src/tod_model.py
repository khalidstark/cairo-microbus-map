"""Time-of-day travel times, CoarseETA-style (RES_030): free-flow time x congestion multiplier(hour, trip percentile), fitted on TomTom
aggregate (historic-traffic) travel times of 44 bus corridors sampled hourly; validated leave-one-corridor-out; split-conformal bands.
Then rebuilds the network with hourly run-time windows (buses scaled, metro unchanged)."""
import json, numpy as np, pandas as pd, copy
rng = np.random.default_rng(3)
H = pd.DataFrame(json.load(open("data/processed/tomtom_hourly.json"))); FF = json.load(open("data/processed/tomtom_freeflow.json")); H["free_s"] = H.pattern.map(lambda p: FF[p]["free_s"]).astype(float)
H["r"] = H.time_s / H.free_s; HRS = sorted(H.hour.unique()); pats = sorted(H.pattern.unique())
free = H.drop_duplicates("pattern").set_index("pattern").free_s  # free-flow s (TomTom no-traffic) per corridor
def zrank(fs, ref): return np.searchsorted(np.sort(ref), fs) / len(ref)
def fit(train_pats, lam=1.0):
    d = H[H.pattern.isin(train_pats)]; ref = free[train_pats].values; out = {}
    for h in HRS:
        x = d[d.hour == h]; z = zrank(free[x.pattern].values, ref) - 0.5; y = np.log(x.r.values)
        a = y.mean(); b = ((z - z.mean()) * (y - a)).sum() / (((z - z.mean()) ** 2).sum() + lam * len(z) * 0.05)
        out[h] = (y.mean() - b * z.mean(), b)
    return out, ref
def predict(model, ref, pat_free, h):
    a, b = model[h]; return pat_free * np.exp(a + b * (zrank(pat_free, ref) - 0.5))
def predict_hour_med(model, ref, pat_free, h): return pat_free * np.exp(model[h][0] + model[h][1] * 0)
# existing 5-point calibration profile (TomTom ratio vs 03:00 at 3, 8, 13, 17.5, 21), applied to night time
prof = json.load(open("data/processed/calibration_profile.json"))["tomtom_target_profile"]; px = sorted(float(k) for k in prof); py = [prof[str(k)] if str(k) in prof else prof[f"{k}"] for k in px]
night = H[H.hour == 3].set_index("pattern").time_s
def old_pred(pat, h): return night[pat] * np.interp(h, px, py) / np.interp(3, px, py)
# leave-one-corridor-out (grouped by 5 folds to keep it fast)
folds = np.array_split(rng.permutation(pats), 11); rows = []
for f in folds:
    tr = [p for p in pats if p not in f]; m, ref = fit(tr)
    for p in f:
        for h in HRS:
            if h == 3: continue
            act = H[(H.pattern == p) & (H.hour == h)].time_s.values
            if len(act) == 0: continue
            rows.append(dict(pattern=p, hour=h, act=act[0], free=free[p], m_free=free[p], m_hour=predict_hour_med(m, ref, free[p], h), m_coarse=predict(m, ref, free[p], h), m_old=old_pred(p, h) if p in night.index else np.nan))
CV = pd.DataFrame(rows)
def met(c):
    e = (CV[c] - CV.act); ae = np.abs(e) / CV.act
    return dict(MAPE_pct=float(100 * ae.mean()), MAE_s=float(np.abs(e).mean()), bias_pct=float(100 * (e / CV.act).mean()), RMSE_pct=float(100 * np.sqrt(((e / CV.act) ** 2).mean())))
val = {"free_flow_only": met("m_free"), "old_5point_profile_on_night_time": met("m_old"), "hourly_median_multiplier": met("m_hour"), "coarseETA_hour_x_percentile": met("m_coarse")}
# split conformal on log error of the best model (calibrate on half the corridors, test on the other half), repeated
cov = []; hw = []
for rep in range(200):
    pp = rng.permutation(pats); a, b = pp[:len(pp) // 2], pp[len(pp) // 2:]
    sc = np.abs(np.log(CV[CV.pattern.isin(a)].m_coarse / CV[CV.pattern.isin(a)].act)); q = np.quantile(sc, np.ceil((len(sc) + 1) * 0.9) / len(sc))
    t = CV[CV.pattern.isin(b)]; cov.append((np.abs(np.log(t.m_coarse / t.act)) <= q).mean()); hw.append(q)
val["conformal90"] = dict(coverage_mean=float(np.mean(cov)), coverage_min=float(np.min(cov)), halfwidth_log=float(np.mean(hw)), halfwidth_pct=float(100 * (np.exp(np.mean(hw)) - 1)))
by_hour = CV.assign(ae=np.abs(CV.m_coarse - CV.act) / CV.act, aeo=np.abs(CV.m_old - CV.act) / CV.act).groupby("hour")[["ae", "aeo"]].mean() * 100
# final fit
model, ref = fit(pats); Rmed = {h: float(np.exp(model[h][0])) for h in HRS}
boot = {h: [] for h in HRS}
for _ in range(300):
    s = rng.choice(pats, len(pats)); d = H[H.pattern.isin(s)]
    for h in HRS: boot[h].append(np.median(d[d.hour == h].r))
prof_out = {str(h): dict(median_ratio=float(H[H.hour == h].r.median()), ci_lo=float(np.percentile(boot[h], 2.5)), ci_hi=float(np.percentile(boot[h], 97.5)), pct_slope=float(model[h][1]), n=int((H.hour == h).sum())) for h in HRS}
# TfC raw profile relation: per-corridor TfC times at 8/13/17/21 vs TomTom same hours (rank correlation of congestion ratios)
C = pd.read_csv("data/processed/calibration_patterns.csv"); C = C[C.pattern.isin(pats)]
tf_vs_tt = {}
for k, h in (("am_peak08", 8), ("pm_peak17", 18), ("evening21", 21)):
    x = H[(H.hour == h)].set_index("pattern").r; y = C.set_index("pattern")[f"tfc_ratio_{k}"]; j = pd.concat([x, y], axis=1, join="inner").dropna()
    tf_vs_tt[k] = dict(spearman=float(j.corr(method="spearman").iloc[0, 1]), n=len(j))
json.dump(dict(profile=prof_out, validation=val, by_hour_mape=by_hour.round(2).to_dict(), tfc_vs_tomtom_corridor_congestion_corr=tf_vs_tt, n_corridors=len(pats), n_calls=len(H), method="TomTom Routing historic-traffic travel time, Sunday 2026-12-06, 44 corridors x 18 hours (first/mid/last stop)"), open("data/processed/tod_model.json", "w"), indent=1)
print(json.dumps(val, indent=1)); print(by_hour.round(1).T.to_string()); print({h: round(Rmed[h], 3) for h in HRS}); print(tf_vs_tt)
# ---- hourly network (bus run times scaled by R(h,z)/R(13,z); metro unchanged). gamma = pass-through of car congestion to buses
import sys
GAMMA = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
net = json.load(open("data/processed/network.json")); km_free = np.polyfit(H.drop_duplicates("pattern").len_m.values / 1000, free[H.drop_duplicates("pattern").index.map(lambda p: p) if False else H.drop_duplicates("pattern").pattern].values, 1)
def factor(z, h):
    a, b = model[h]; a13, b13 = model[13]; return float(np.exp(GAMMA * ((a + b * (z - .5)) - (a13 + b13 * (z - .5)))))
nw = {"bounds": [(23400, 25200, 6)] + [(h * 3600, (h + 1) * 3600, h) for h in range(7, 23)]}
out = copy.deepcopy(net)
for p in out["patterns"]:
    base = [w for w in p["wins"] if w["s"] <= 46800 < w["e"]][0]
    z = float(np.clip(zrank(np.polyval(km_free, p["cum_km"][-1]), ref), 0, 1))
    wins = []
    for s, e, h in nw["bounds"]:
        ow = [w for w in p["wins"] if w["s"] <= s + 1800 < w["e"]]; hd = (ow[0] if ow else base)["h"]
        f = factor(z, h) if p["mode"] == "bus" else 1.0
        wins.append(dict(s=s, e=e, h=hd, arr=[int(round(x * f)) for x in base["arr"]], dep=[int(round(x * f)) for x in base["dep"]]))
    p["wins"] = wins
json.dump(out, open("data/processed/network_hourly.json", "w"), separators=(",", ":")); print("network_hourly written")
