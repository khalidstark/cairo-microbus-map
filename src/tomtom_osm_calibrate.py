"""RES_083 stage 2: hand labels (by the agent from rendered overlays, sheets 0-1; NOT field truth) -> calibration of the join score."""
import json, numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
# sheet0 #0-29: f f f f f p f f f p f? ... written explicitly below to avoid index slips
# explicit per-panel labels read from the sheet: 0f 1f 2f 3f 4f 5p 6f 7f 8f 9p 10f 11p 12p 13w 14w 15f 16f 17f 18f 19p 20f 21f 22f 23w 24f 25f 26f 27f 28w 29f
L0 = ["f","f","f","f","f","p","f","f","f","p","f","p","p","w","w","f","f","f","f","p","f","f","f","w","f","f","f","f","w","f"]
# sheet1 #30-59: 30w 31f 32f 33f 34f 35f 36f 37f 38w 39p 40f 41f 42w 43f 44w 45w 46f 47f 48f 49f 50f 51f 52w 53p 54w 55w 56p 57f 58f 59p
L1 = ["w","f","f","f","f","f","f","f","w","p","f","f","w","f","w","w","f","f","f","f","f","f","w","p","w","w","p","f","f","p"]
S = pd.read_csv("data/processed/gap/tomtom_osm_label_sample.csv"); S["label"] = L0 + L1
y_full = (S.label == "f").astype(int).values; y_ok = (S.label.isin(["f", "p"])).astype(int).values; sc = S.score.values
def ece(p, y, bins=5):
    e = 0; q = np.quantile(p, np.linspace(0, 1, bins + 1)); q[-1] += 1e-9
    for a, b in zip(q[:-1], q[1:]):
        m = (p >= a) & (p < b)
        if m.any(): e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)
cv = StratifiedKFold(5, shuffle=True, random_state=0); iso_ok = np.zeros(len(S)); iso_full = np.zeros(len(S))
strat = S.label.map({"f": 0, "p": 1, "w": 2}).values
for tr, te in cv.split(sc, strat):
    iso_ok[te] = IsotonicRegression(out_of_bounds="clip").fit(sc[tr], y_ok[tr]).predict(sc[te]); iso_full[te] = IsotonicRegression(out_of_bounds="clip").fit(sc[tr], y_full[tr]).predict(sc[te])
# three-class logistic on (score, cover_t, cover_o, bearing) + split-conformal prediction sets (LOO-style 5-fold)
F = S[["score", "cover_t", "cover_o", "bear"]].values; cls = ["f", "p", "w"]; P = np.zeros((len(S), 3))
for tr, te in cv.split(F, strat):
    m = LogisticRegression(max_iter=500, C=2.0).fit(F[tr], S.label.values[tr]); P[te] = m.predict_proba(F[te])[:, [list(m.classes_).index(c) for c in cls]]
yi = S.label.map({c: i for i, c in enumerate(cls)}).values; nonconf = 1 - P[np.arange(len(S)), yi]; q = np.quantile(nonconf, np.ceil((len(S) + 1) * 0.8) / len(S))
sets = [(P[i] >= 1 - q) for i in range(len(S))]; cover = float(np.mean([sets[i][yi[i]] for i in range(len(S))])); size = float(np.mean([s.sum() for s in sets]))
band = S[(S.score >= .5) & (S.score <= .85)]; cnt = S.label.value_counts().to_dict()
out = dict(n_labelled=len(S), label_counts=cnt, labelled_by="the analysing agent, from overlays of TomTom segment (red) over best OSM candidate (blue); no field check", share_full=float((S.label == "f").mean()), share_partial=float((S.label == "p").mean()), share_wrong=float((S.label == "w").mean()),
           raw_score_ece_partial_counts_correct=ece(sc, y_ok), raw_score_ece_partial_counts_wrong=ece(sc, y_full), isotonic_cv_ece_partial_counts_correct=ece(iso_ok, y_ok), isotonic_cv_ece_partial_counts_wrong=ece(iso_full, y_full),
           mid_band_score_0p5_0p85_labels=band.label.value_counts().to_dict(), accuracy_3class_cv=float((np.array(cls)[P.argmax(1)] == S.label.values).mean()), conformal_80_set_coverage_resub=cover, conformal_80_mean_set_size=size,
           note="n=60 is small: intervals are wide; segments from TomTom flow tile zoom 14 are long (median ~6 km) so 'partial' is common. Use: only transfer segment speed to an OSM way when calibrated P(full) high; we use TomTom travel times from the routing API (no edge join needed) for all headline numbers.")
json.dump(out, open("data/processed/tomtom_osm_join_quality.json", "w"), indent=1); print(json.dumps(out, indent=1))
