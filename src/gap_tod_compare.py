"""Paired comparison on the same trips: 9-window calibrated network (base) vs hourly CoarseETA network."""
import json, pandas as pd, numpy as np
A = pd.read_parquet("data/processed/gap/gap_analysis_base.parquet"); H = pd.read_parquet("data/processed/gap/gap_route_hourly.parquet")[["tid", "K3_ok", "K3_total", "K3_iv", "K3_wait"]]
M = A.merge(H, on="tid", suffixes=("", "_h")); M = M[M.tr_min.notna() & M.K3_total.notna()].copy(); M["h_min"] = M.K3_total / 60
M["d"] = M.h_min - M.tr_min; M["rel"] = M.h_min / M.tr_min
out = dict(n_paired=len(M), median_change_min=float(M.d.median()), median_ratio_hourly_over_base=float(M.rel.median()), p10=float(M.rel.quantile(.1)), p90=float(M.rel.quantile(.9)),
           car_faster_share_hourly=float((M.h_min > M.car_min).mean()), median_gap_hourly=float((M.h_min - M.car_min).median()), median_gap_base=float(M.gap_min.median()),
           by_hour={int(h): dict(n=int(len(g)), base_min=float(g.tr_min.median()), hourly_min=float(g.h_min.median()), iv_base=float((g.K3_iv / 60).median()), iv_hourly=float((g.K3_iv_h / 60).median()), car_min=float(g.car_min.median())) for h, g in M.groupby("hr") if len(g) >= 15})
json.dump(out, open("data/processed/gap/gap_tod_compare.json", "w"), indent=1); print(json.dumps(out, indent=1)[:1800])
