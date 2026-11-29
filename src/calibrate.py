"""Compare TfC (2019) scheduled run times with TomTom (2026 historical-traffic predictions) for 88 sampled patterns; ML to extend congestion factors."""
import json, numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import mean_absolute_error, r2_score
net = json.load(open("data/processed/network_raw.json")); S = net["stops"]; pats = {p["id"]: p for p in net["patterns"]}
r = pd.DataFrame(json.load(open("data/processed/tomtom_corridors.json")))
tt = r.pivot(index="pattern", columns="t", values="travelTimeInSeconds"); nt = r.groupby("pattern").noTrafficTravelTimeInSeconds.median(); L = r.groupby("pattern").lengthInMeters.median()
WIN = {"am_peak08": 28800, "midday13": 46800, "pm_peak17": 61200, "evening21": 75600}
rows = []
for pid in tt.index:
    p = pats[pid]; row = {"pattern": pid, "agency": p["agency"], "n_stops": len(p["stops"]), "km_stops": p["cum_km"][-1], "car_km": L[pid] / 1000, "free_s": nt[pid], "night_s": tt.loc[pid, "night03"]}
    for k, s in WIN.items():
        w = [w for w in p["wins"] if w["s"] == s][0]; row[f"tfc_{k}"] = w["arr"][-1]; row[f"tt_{k}"] = tt.loc[pid, k]
    mid = S[p["stops"][len(p["stops"]) // 2]]; row["lat"], row["lon"] = mid["lat"], mid["lon"]; row["headway_peak"] = [w for w in p["wins"] if w["s"] == 28800][0]["h"]
    rows.append(row)
d = pd.DataFrame(rows)
for k in WIN:
    d[f"tt_ratio_{k}"] = d[f"tt_{k}"] / d.night_s; d[f"tfc_ratio_{k}"] = d[f"tfc_{k}"] / d["tfc_midday13"]
summ = {"n_patterns": len(d), "median_car_kmh_night": float(np.median(d.car_km / (d.night_s / 3600))),
        "median_car_kmh_peak08": float(np.median(d.car_km / (d.tt_am_peak08 / 3600))), "median_car_kmh_pm17": float(np.median(d.car_km / (d.tt_pm_peak17 / 3600))),
        "median_bus_kmh_tfc_midday": float(np.median(d.km_stops / (d.tfc_midday13 / 3600))),
        "median_tfc_over_tomtom_midday": float(np.median(d.tfc_midday13 / d.tt_midday13)),
        "median_tomtom_ratio_vs_night": {k: float(d[f"tt_ratio_{k}"].median()) for k in WIN},
        "median_tfc_ratio_vs_midday": {k: float(d[f"tfc_ratio_{k}"].median()) for k in WIN},
        "tfc_profile_identical_across_routes": bool(d.tfc_ratio_am_peak08.std() < 0.01), "tfc_ratio_am_std": float(d.tfc_ratio_am_peak08.std())}
# ML: predict TomTom peak congestion index (pm17/night) from route features, CV grouped (spatial-ish via lat/lon bins)
d["cong_pm"] = d.tt_pm_peak17 / d.night_s
X = pd.get_dummies(d[["agency"]]).astype(float).join(d[["n_stops", "km_stops", "car_km", "lat", "lon", "headway_peak"]])
X["detour"] = d.km_stops / d.car_km; y = d.cong_pm
grp = (d.lat.round(1).astype(str) + d.lon.round(1).astype(str)).factorize()[0]
cv = GroupKFold(n_splits=5)
gb = GradientBoostingRegressor(n_estimators=150, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=0)
pg = cross_val_predict(gb, X, y, cv=cv, groups=grp); base = np.full(len(y), y.mean())
ml = {"target": "TomTom 17:30 / 03:00 travel-time ratio per route", "cv": "GroupKFold(5) by 0.1-degree location cell", "n": len(d), "target_mean": float(y.mean()), "target_std": float(y.std()),
      "gbr_mae": float(mean_absolute_error(y, pg)), "gbr_r2": float(r2_score(y, pg)), "baseline_mean_mae": float(mean_absolute_error(y, base)), "baseline_r2": float(r2_score(y, base))}
# Level calibration: does TfC time track TomTom? regress tfc_midday on tt_midday
sl = np.polyfit(d.tt_midday13, d.tfc_midday13, 1); ml["tfc_vs_tomtom_midday_corr"] = float(d.tfc_midday13.corr(d.tt_midday13)); ml["tfc_vs_tomtom_slope"] = float(sl[0])
json.dump({"summary": summ, "ml": ml}, open("data/processed/calibration.json", "w"), indent=1); d.to_csv("data/processed/calibration_patterns.csv", index=False)
print(json.dumps({"summary": summ, "ml": ml}, indent=1))

# ---- time-of-day factors: scale TfC run times so the median profile follows the TomTom curve (relative to midday)
raw_prof = {}
for w0 in [w["s"] for w in pats[next(iter(pats))]["wins"]]:
    v = [ [w for w in p["wins"] if w["s"] == w0][0]["arr"][-1] / [w for w in p["wins"] if w["s"] == 46800][0]["arr"][-1] for p in pats.values() if p["mode"] == "bus"]
    raw_prof[w0] = float(np.median(v))
tt_pts = {3.0: 1 / summ["median_tomtom_ratio_vs_night"]["midday13"], 8.0: summ["median_tomtom_ratio_vs_night"]["am_peak08"] / summ["median_tomtom_ratio_vs_night"]["midday13"], 13.0: 1.0,
          17.5: summ["median_tomtom_ratio_vs_night"]["pm_peak17"] / summ["median_tomtom_ratio_vs_night"]["midday13"], 21.0: summ["median_tomtom_ratio_vs_night"]["evening21"] / summ["median_tomtom_ratio_vs_night"]["midday13"]}
xs = sorted(tt_pts); fac = {}
ends = {}
for p in pats.values():
    for w in p["wins"]: ends[w["s"]] = w["e"]
for w0, e in ends.items():
    mid = (w0 + e) / 7200; tgt = float(np.interp(mid, xs, [tt_pts[x] for x in xs])); fac[w0] = round(tgt / raw_prof[w0], 4)
json.dump({str(k): v for k, v in sorted(fac.items())}, open("data/processed/time_factors.json", "w"), indent=1)
json.dump({"tfc_raw_profile_vs_midday": raw_prof, "tomtom_target_profile": tt_pts, "factors": fac}, open("data/processed/calibration_profile.json", "w"), indent=1); print(raw_prof, fac)
