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
# Fare model (ASSUMPTION calibrated to sourced anchors, see docs/DATA_SOURCES.md)
def microbus_fare(km):
    return float(min(20.0, max(5.0, round((3.5 + 0.7 * km) * 2) / 2)))
def metro_fare(n_stations):
    # Cairo governorate tiers by stations travelled: <=9 -> 10, <=16 -> 12, <=23 -> 15, else 20
    return 10.0 if n_stations <= 9 else 12.0 if n_stations <= 16 else 15.0 if n_stations <= 23 else 20.0
