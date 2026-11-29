"""Adds best-case bounds (no common-lines pooling of parallel routes makes expected waits pessimistic) to the gap summary; reads the analysis table."""
import json, pandas as pd, numpy as np
A = pd.read_parquet("data/processed/gap/gap_analysis_base.parquet"); D = A[A.tr_min.notna()].copy(); S = json.load(open("data/processed/gap/gap_summary_base.json")); b = {}
for lab, f in (("waits_halved", 0.5), ("zero_wait_perfect_connections", 0.0)):
    tm = D.tr_min - (1 - f) * D.K3_wait / 60; b[lab] = dict(car_faster_share=float((tm > D.car_min).mean()), median_gap_min=float((tm - D.car_min).median()), median_ratio=float((tm / D.car_min).median()))
tm = D.tr_min - D.K3_wait / 60
b["zero_wait_and_car_at_slow_end"] = dict(car_faster_share=float((tm > D.car_hi / 60).mean()))
b["zero_wait_and_car_plus5min_parking"] = dict(car_faster_share=float((tm > D.car_min + 5).mean()), median_gap_min=float((tm - D.car_min - 5).median()))
b["zero_wait_zero_transfer_walk_car_slow_end"] = dict(car_faster_share=float(((tm - D.K3_xfer_walk / 60) > D.car_hi / 60).mean()))
S["bounds"] = b; json.dump(S, open("data/processed/gap/gap_summary_base.json", "w"), indent=1); print(json.dumps(b, indent=1))
