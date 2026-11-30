"""Check the modelled microbus fare against official line fares. Writes data/processed/fare_anchors.json.
Official fares: Giza governorate decision in force from 10 Mar 2026 (after the fuel-price rise), as listed by Youm7,
https://www.youm7.com/7335065 (published 10 Mar 2026, read 2026-11-30). Only lines that can be matched to a surveyed TfC route are used;
the line length is the TfC route's stop-to-stop length (the same distance measure the router uses)."""
import json, sys, numpy as np
sys.path.insert(0, "src"); from common import microbus_fare, MICRO_MIN, MICRO_MAX, MICRO_A, MICRO_B
GIZA = "Giza governorate tariff in force from 10 Mar 2026, Youm7 10 Mar 2026, https://www.youm7.com/7335065"
CAIRO = "Cairo governorate tariff in force from 10 Mar 2026 (bands by line type), Shbabbek 10 Mar 2026, https://shbabbek.com/show/267583"
ANCHORS = [  # (official line, EGP or (low, high) band, matched TfC routes, source)
    ("Giza Square - end of Haram", 9.5, ["COOP_GZ006", "COOP_GZ019"], GIZA),          # Haram Mashaal, Remaya Square
    ("Giza Square - Omraneyya / Saft El Laban", 8.0, ["P_O_14_GZ061"], GIZA),
    ("Imbaba - Tahrir Square", 8.0, ["P_O_14_IG017"], GIZA),                           # Abd Al Moneim Riad - Imbaba
    ("Bulaq Al Dakrur - Nahia", 8.0, ["P_O_14_GZ026"], GIZA),
    ("Marioteya station (Haram) - Maadi", 16.0, ["P_O_14_IG034", "P_O_14_IG035"], GIZA),
    ("Abdel Moneim Riad - Faisal (long connecting line, 11-13 EGP)", (11.0, 13.0), ["P_O_14_IG015"], CAIRO),
    ("10th District - Ramses (long connecting line, 11-13 EGP)", (11.0, 13.0), ["P_O_14_CA054"], CAIRO),
]
UNMATCHED = [  # official fares with no unambiguous TfC route; listed for the record, not used in the fit
    ("Cairo University metro - Faisal, and Moneeb - Imbaba (Giza)", 10.5), ("Warraq - Kit Kat (Giza)", 7.0), ("to Abboud (Giza)", 10.5), ("Haram ring road (Giza)", 11.0),
    ("Giza Square - Tagamoa, New Cairo (Giza)", 20.5), ("Giza Square - 6th of October (Giza)", 19.0),
    ("Cairo short lines inside a district, e.g. Sayeda Aisha, Zawya Al Hamra, Shubra, Mazallat, Maadi (7 to 8 EGP)", 8.0),
    ("Cairo medium lines, e.g. Matareya - Attaba, Ain Shams - Roxy", "8.5 or 9"), ("Cairo, Dawaran Shubra - Haram", "11 to 13"), ("Downtown - 6th of October (Cairo)", "17 to 20")]
net = json.load(open("data/processed/network.json")); L = {}
for p in net["patterns"]: L.setdefault(p["route"], []).append(p["cum_km"][-1])
rows = []
for name, fare, routes, src in ANCHORS:
    for r in routes:
        km = float(np.mean(L[r])); mid = float(np.mean(fare)); lo, hi = (fare, fare) if not isinstance(fare, tuple) else fare
        m = microbus_fare(km); rows.append(dict(line=name, official_egp=mid, official_low=lo, official_high=hi, tfc_route=r, km=round(km, 2), model_egp=m, error=m - mid, outside_official_by=max(lo - m, m - hi, 0.0), source=src))
# least-squares line through the anchors above the floor (official fare > 8 EGP); lines at the floor do not inform the slope
fit = [(r["km"], r["official_egp"]) for r in rows if r["official_egp"] > MICRO_MIN]
b, a = np.polyfit([x for x, _ in fit], [y for _, y in fit], 1)
err = np.array([r["error"] for r in rows])
out = dict(model=f"clamp({MICRO_A} + {MICRO_B} km, {MICRO_MIN}, {MICRO_MAX}) rounded to 0.5 EGP, applied to the distance ridden",
           least_squares_fit=dict(intercept=round(float(a), 2), per_km=round(float(b), 3), n=len(fit), note="src/common.py uses these values rounded to 4.5 and 0.6"),
           n=len(rows), mean_abs_error_egp=round(float(np.abs(err).mean()), 2), max_abs_error_egp=float(np.abs(err).max()), official_range_egp=[7.0, 20.5], anchors=rows,
           official_lines_not_matched=[dict(line=a_, official_egp=b_) for a_, b_ in UNMATCHED],
           caveat="The tariff is set per line. What a rider pays for part of a line (stage fares) is not published; charging by distance ridden with an 8 EGP floor is our assumption. Seven routes is a small sample and the fit is in-sample.")
json.dump(out, open("data/processed/fare_anchors.json", "w"), indent=1, ensure_ascii=False)
for r in rows: print(r["tfc_route"], r["km"], r["official_low"], r["official_high"], r["model_egp"], r["error"])
print("LS fit", a, b, "MAE", out["mean_abs_error_egp"], "max", out["max_abs_error_egp"])
