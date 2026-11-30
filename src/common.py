import numpy as np
R = 6371.0088
def hav(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))
def hms(x):
    h, m, s = str(x).split(":"); return int(h) * 3600 + int(m) * 60 + int(s)
def fmt(sec):
    sec = int(round(sec)); return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"
# Fares. Sources, dates and URLs: docs/DATA_SOURCES.md "Fares".
# OFFICIAL flat fares (Cairo governorate decision of 10 Mar 2026): CTA regular bus 13 EGP, mass-transit minibus 19 EGP.
# OFFICIAL metro tiers (Ministry of Transport, in force from 27 Mar 2026): <=9 stations 10, <=16 12, <=23 15, <=39 20 EGP; one ticket covers line changes.
# MODELLED (not a tariff): microbus / 8-seater / coop / Mwasalat Misr fare for the distance ridden,
#   clamp(4.5 + 0.6 km, 8, 20.5) rounded to 0.5. Line = least-squares fit to official 10 Mar 2026 line fares (Giza list and Cairo bands)
#   matched to 6 surveyed TfC routes above the floor; floor and cap from the official range (scripts/fare_check.py, data/processed/fare_anchors.json).
FLAT_FARE = {"CTA": 13.0, "CTA_M": 19.0}
MICRO_A, MICRO_B, MICRO_MIN, MICRO_MAX = 4.5, 0.6, 8.0, 20.5
def microbus_fare(km):
    return float(min(MICRO_MAX, max(MICRO_MIN, round((MICRO_A + MICRO_B * km) * 2) / 2)))
def bus_fare(agency, km):
    return FLAT_FARE.get(agency) or microbus_fare(km)
def metro_fare(n_stations):
    return 10.0 if n_stations <= 9 else 12.0 if n_stations <= 16 else 15.0 if n_stations <= 23 else 20.0
def price_legs(legs, pats):
    """Set leg['fare'] on ride legs and return the total. Consecutive metro rides (walk legs between them allowed) share ONE ticket
    priced on the total number of stations travelled; every bus / microbus boarding pays its own fare."""
    total = 0.0; chain = None
    for l in legs:
        if l["type"] != "ride": continue
        p = pats[l["pattern"]]
        if p["mode"] == "metro":
            n = abs(l["apos"] - l["bpos"])
            if chain is None: chain = [l, n]; l["fare"] = metro_fare(n)
            else:
                chain[1] += n; total -= chain[0]["fare"]; chain[0]["fare"] = metro_fare(chain[1]); l["fare"] = 0.0; l["same_ticket"] = True
            total += chain[0]["fare"]
        else:
            chain = None; l["fare"] = bus_fare(p["agency"], p["cum_km"][l["apos"]] - p["cum_km"][l["bpos"]]); total += l["fare"]
    return total
