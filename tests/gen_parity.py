"""Writes tests/parity_cases.json: Python router results on 60 random OD pairs; tests/parity.js checks the JS twin gives the same."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "src"); import router
net = router.Net(sys.argv[1] if len(sys.argv) > 1 else "data/processed/network.json"); rng = np.random.default_rng(3)
P = pd.read_parquet("data/processed/popgrid.parquet"); P = P[P["pop"] > 1500]
cases = []
for _ in range(60):
    a, b = rng.choice(len(P), 2); t = int(rng.choice([8, 13, 17, 21])) * 3600
    o = (float(P.lat.iloc[a]), float(P.lon.iloc[a])); d = (float(P.lat.iloc[b]), float(P.lon.iloc[b])); r = net.plan(o, d, t)
    cases.append({"o": o, "d": d, "t": t, **({"err": r["error"]} if "error" in r else {k: [r[k]["arrive"], r[k]["fare"], r[k]["k"]] for k in ("fastest", "fewest", "cheapest")})})
json.dump(cases, open("tests/parity_cases.json", "w")); print(len(cases), sum("err" in c for c in cases), "errors/no-route")
