"""Check the modelled microbus fare against official line fares. Writes data/processed/fare_anchors.json.
Official fares: Giza governorate decision in force from 10 Mar 2026 (after the fuel-price rise), as listed by Youm7,
https://www.youm7.com/7335065 (published 10 Mar 2026, read 2026-11-30). Only lines that can be matched to a surveyed TfC route are used;
the line length is the TfC route's stop-to-stop length (the same distance measure the router uses)."""
import json, sys, numpy as np
sys.path.insert(0, "src"); from common import microbus_fare, MICRO_MIN, MICRO_MAX
SRC = "Giza governorate tariff of 10 Mar 2026, Youm7 https://www.youm7.com/7335065"
ANCHORS = [  # (official line, EGP, matched TfC routes)
    ("Giza Square - end of Haram", 9.5, ["COOP_GZ006", "COOP_GZ019"]),          # Haram Mashaal, Remaya Square
    ("Giza Square - Omraneyya / Saft El Laban", 8.0, ["P_O_14_GZ061"]),
    ("Imbaba - Tahrir Square", 8.0, ["P_O_14_IG017"]),                           # Abd Al Moneim Riad - Imbaba
    ("Bulaq Al Dakrur - Nahia", 8.0, ["P_O_14_GZ026"]),
    ("Marioteya station (Haram) - Maadi", 16.0, ["P_O_14_IG034", "P_O_14_IG035"]),
]
UNMATCHED = [  # official fares with no unambiguous TfC route; listed for the record, not used in the error figure
    ("Cairo University metro - Faisal, and Moneeb - Imbaba", 10.5), ("Warraq - Kit Kat", 7.0), ("to Abboud", 10.5), ("Haram ring road", 11.0),
    ("Giza Square - Tagamoa (New Cairo)", 20.5), ("Giza Square - 6th of October", 19.0)]
net = json.load(open("data/processed/network.json")); L = {}
for p in net["patterns"]: L.setdefault(p["route"], []).append(p["cum_km"][-1])
rows = []
for name, fare, routes in ANCHORS:
    for r in routes:
        km = float(np.mean(L[r])); rows.append(dict(line=name, official_egp=fare, tfc_route=r, km=round(km, 2), model_egp=microbus_fare(km), error=microbus_fare(km) - fare))
err = np.array([r["error"] for r in rows])
out = dict(source=SRC, model=f"clamp(3.5 + 0.7 km, {MICRO_MIN}, {MICRO_MAX}) rounded to 0.5 EGP, applied to the distance ridden", n=len(rows), mean_abs_error_egp=float(np.abs(err).mean()), max_abs_error_egp=float(np.abs(err).max()),
           official_range_egp=[7.0, 20.5], anchors=rows, official_lines_not_matched=[dict(line=a, official_egp=b) for a, b in UNMATCHED],
           caveat="The tariff is set per line. What a rider pays for part of a line (stage fares) is not published; charging by distance ridden with an 8 EGP floor is our assumption.")
json.dump(out, open("data/processed/fare_anchors.json", "w"), indent=1, ensure_ascii=False)
for r in rows: print(r)
print("MAE", out["mean_abs_error_egp"], "max", out["max_abs_error_egp"])
