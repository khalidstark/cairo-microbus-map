"""TomTom car time (traffic=true, Sunday 2026-12-06 at the survey hour) for a stratified sample of 520 OD trips. Cached."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "src"); import tomtom_client as tt
T = pd.read_parquet("data/raw/gap_trips.parquet")
rng = np.random.default_rng(11)
T["q"] = pd.qcut(T.euclid_km, 5, labels=False); T["hb"] = pd.cut(T.hr, [5, 9, 15, 19, 24], labels=False)
S = T.groupby(["q", "hb"], group_keys=False).apply(lambda g: g.sample(min(len(g), 26), random_state=3))
print(len(S), flush=True); rows = []
for _, r in S.iterrows():
    o = tt.route([(r.olat, r.olon), (r.dlat, r.dlon)], f"2026-12-06T{min(r.hr,23):02d}:00:00+02:00")
    if o: rows.append(dict(tid=int(r.tid), **o))
    if len(rows) % 50 == 0: print(len(rows), flush=True)
pd.DataFrame(rows).to_csv("data/processed/gap/tomtom_trip_car.csv", index=False); print("done", len(rows))
