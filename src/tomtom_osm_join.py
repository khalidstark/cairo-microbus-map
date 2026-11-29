"""TomTom flow segment -> OSM way join (RES_083 idea). Stage 1: candidate generation + score. Stage 2 (after labelling): isotonic/conformal calibration."""
import json, sys, numpy as np, pandas as pd
from shapely.geometry import LineString
from shapely.strtree import STRtree
import geopandas as gpd
from pyproj import Transformer
T = Transformer.from_crs(4326, 32636, always_xy=True)
def proj(coords): return LineString([T.transform(lon, lat) for lat, lon in coords])
R = json.load(open("data/raw/osm/roads.json"))["elements"]
ways = [(w["id"], w["tags"].get("highway"), w["tags"].get("name:en") or w["tags"].get("name"), LineString([T.transform(p["lon"], p["lat"]) for p in w["geometry"]])) for w in R if w.get("geometry") and len(w["geometry"]) > 1]
tree = STRtree([w[3] for w in ways]); SEG = json.load(open("data/processed/tomtom_flow_segments.json"))
def bearing(l):
    a, b = l.coords[0], l.coords[-1]; return np.degrees(np.arctan2(b[0] - a[0], b[1] - a[1])) % 180
rows = []
for i, s in enumerate(SEG):
    if len(s["coords"]) < 2: continue
    L = proj(s["coords"]); buf = L.buffer(15); cand = tree.query(L.buffer(35)); best = None
    for ci in cand:
        wid, hw, nm, wl = ways[ci]; inter = wl.intersection(buf)
        cover_o = inter.length / wl.length if wl.length else 0; cover_t = L.intersection(wl.buffer(15)).length / L.length
        # bearing of the shared part
        d = abs(bearing(L) - (bearing(inter if inter.geom_type == "LineString" and inter.length > 5 else wl))); d = min(d, 180 - d)
        sc = cover_t * max(0, np.cos(np.radians(d))) 
        if best is None or sc > best["score"]: best = dict(wid=wid, hw=hw, name=nm, cover_t=cover_t, cover_o=cover_o, bear=d, score=sc)
    rows.append(dict(i=i, frc=s["frc"], seg_m=L.length, n_cand=len(cand), **(best or dict(wid=None, hw=None, name=None, cover_t=0, cover_o=0, bear=90, score=0))))
M = pd.DataFrame(rows); M.to_csv("data/processed/gap/tomtom_osm_candidates.csv", index=False); print(M.describe().round(2).T)
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
rng = np.random.default_rng(4); sel = M.sort_values("i").iloc[rng.permutation(len(M))[:60]].reset_index(drop=True)
wd = {w[0]: w for w in ways}
for sheet in range(2):
    fig, axs = plt.subplots(5, 6, figsize=(18, 15))
    for k, ax in enumerate(axs.ravel()):
        r = sel.iloc[sheet * 30 + k]; L = proj(SEG[int(r.i)]["coords"]); c = L.interpolate(0.5, normalized=True); ax.set_xlim(c.x - 350, c.x + 350); ax.set_ylim(c.y - 350, c.y + 350)
        for ci in tree.query(c.buffer(500)):
            x, y = ways[ci][3].xy; ax.plot(x, y, color="#bbb", lw=1)
        if r.wid in wd: x, y = wd[r.wid][3].xy; ax.plot(x, y, color="#1f6fd0", lw=4, alpha=.8)
        x, y = L.xy; ax.plot(x, y, color="#e02020", lw=2)
        ax.plot(x[0], y[0], "ko", ms=4); ax.set_title(f"#{sheet*30+k} s={r.score:.2f}", fontsize=11); ax.set_xticks([]); ax.set_yticks([]); ax.set_aspect("equal")
    plt.tight_layout(); plt.savefig(f"/private/tmp/claude-501/-Users-khalid-Downloads/0f972ab7-65c2-4d40-98cc-eef08f56f6ef/scratchpad/sheet{sheet}.png", dpi=55); plt.close()
sel.to_csv("data/processed/gap/tomtom_osm_label_sample.csv", index=False)
