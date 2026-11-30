"""Frequency-based RAPTOR (expected-wait model) over data/processed/network.json.
Wait = min(h/2, MAX_WAIT) at each boarding. Walking = haversine * DETOUR / WALK_MS; access / egress walk <= MAX_ACCESS (800 m of walking = 615 m straight-line), transfer walk <= MAX_XFER. JS twin: web/router.js (cross-tested)."""
import json, math, numpy as np
from scipy.spatial import cKDTree
from common import hav, bus_fare, metro_fare, price_legs
WALK_MS, DETOUR, MAX_ACCESS, MAX_XFER, MAX_WAIT, K = 1.25, 1.3, 800.0, 400.0, 1800.0, 4
class Net:
    def __init__(self, path="data/processed/network.json", raw=None, walk_ms=WALK_MS, max_xfer=MAX_XFER):
        """raw: pre-built network dict (disruption scenarios); walk_ms / max_xfer: slower-walker profiles (default = product values)."""
        self.walk_ms = walk_ms; self.max_xfer = max_xfer
        n = raw if raw is not None else json.load(open(path)); self.raw = n; self.stops = n["stops"]; self.pats = n["patterns"]
        self.lat = np.array([s["lat"] for s in self.stops]); self.lon = np.array([s["lon"] for s in self.stops])
        self.kx = 111.32 * math.cos(math.radians(30.05)); self.xy = np.c_[self.lon * self.kx * 1000, self.lat * 110.57 * 1000]
        self.tree = cKDTree(self.xy)
        self.xfer = [[] for _ in self.stops]
        for i, js in enumerate(self.tree.query_ball_point(self.xy, max_xfer / DETOUR)):
            for j in js:
                if j != i: self.xfer[i].append((j, float(np.hypot(*(self.xy[i] - self.xy[j]))) * DETOUR / walk_ms))
        self.sp = {}  # stop -> [(pat, pos)]
        for pi, p in enumerate(self.pats):
            for k, s in enumerate(p["stops"]): self.sp.setdefault(s, []).append((pi, k))
    def access(self, lat, lon, maxd=MAX_ACCESS):
        x, y = lon * self.kx * 1000, lat * 110.57 * 1000
        return [(j, float(np.hypot(*(self.xy[j] - (x, y)))) * DETOUR / self.walk_ms) for j in self.tree.query_ball_point([x, y], maxd / DETOUR)]
    def window(self, p, t):
        for w in p["wins"]:
            if w["s"] <= t < w["e"]: return w
        return None
    def leg_fare(self, p, i, j):
        if p["mode"] == "metro": return metro_fare(abs(j - i))
        return bus_fare(p["agency"], p["cum_km"][j] - p["cum_km"][i])
    def run(self, origins, t0, kmax=K, speed=1.0):
        """origins: [(stop, walk_s)] -> tau[k][stop] best arrival after k boardings, plus parents."""
        N = len(self.stops); INF = 1e12
        tau = [np.full(N, INF) for _ in range(kmax + 1)]; par = [dict() for _ in range(kmax + 1)]
        best = np.full(N, INF)
        for s, w in origins:
            if t0 + w < tau[0][s]: tau[0][s] = t0 + w; par[0][s] = ("access", None, w)
        best[:] = tau[0]
        marked = {int(s) for s in np.nonzero(tau[0] < INF)[0]}
        for k in range(1, kmax + 1):
            tau[k][:] = tau[k - 1]; newm = set()
            seen = {}
            for s in marked:
                for pi, pos in self.sp.get(s, ()):
                    if pi not in seen or pos < seen[pi]: seen[pi] = pos
            for pi, pos0 in seen.items():
                p = self.pats[pi]; stops = p["stops"]; X = None; cur = None
                for pos in range(pos0, len(stops)):
                    s = stops[pos]
                    if cur is not None:
                        a = X + cur["arr"][pos]
                        if a < best[s] and a < tau[k][s]: tau[k][s] = a; best[s] = a; newm.add(s); par[k][s] = ("ride", pi, boardpos, pos)
                    t = tau[k - 1][s]
                    if t < INF:
                        w = self.window(p, t)
                        if w is not None:
                            wait = min(w["h"] / 2, MAX_WAIT); xn = t + wait - w["dep"][pos]
                            if X is None or xn < X: X, cur, boardpos = xn, w, pos
            # footpaths
            ride_arr = {s: tau[k][s] for s in newm}  # snapshot: walk only after riding, no walk-walk chains (order independent)
            for s, ts in ride_arr.items():
                for j, wt in self.xfer[s]:
                    a = ts + wt
                    if a < best[j] and a < tau[k][j]: tau[k][j] = a; best[j] = a; newm.add(j); par[k][j] = ("walk", s, wt)
            marked = newm
            if not marked: break
        return tau, par
    def journey(self, tau, par, k, dest_stops, t0):
        """best arrival at destination via round k. dest_stops: [(stop, walk_s)]."""
        bs, bt = None, 1e12
        for s, w in dest_stops:
            if tau[k][s] + w < bt: bt, bs = tau[k][s] + w, s
        if bs is None or bt >= 1e11: return None
        legs = []; s = bs; kk = k; guard = 0
        while guard < 50:
            guard += 1; pr = par[kk].get(s)
            if pr is None: break
            if pr[0] == "access": legs.append({"type": "walk", "to": s, "sec": pr[2]}); break
            if pr[0] == "walk": legs.append({"type": "walk", "from": pr[1], "to": s, "sec": pr[2]}); s = pr[1]; continue
            _, pi, bp, ap = pr; p = self.pats[pi]; legs.append({"type": "ride", "pattern": pi, "from": p["stops"][bp], "to": s, "bpos": bp, "apos": ap})
            s = p["stops"][bp]; kk -= 1
        legs.reverse()
        # walk to destination handled by caller
        return {"k": k, "arrive": bt, "legs": legs, "fare": price_legs(legs, self.pats), "dest_stop": bs}
    def plan(self, o, d, t0):
        oa, da = self.access(*o), self.access(*d)
        if not oa or not da: return {"error": "no stop within an 800 m walk of origin or destination"}
        tau, par = self.run(oa, t0)
        js = [self.journey(tau, par, k, da, t0) for k in range(0, K + 1)]
        js = [j for j in js if j and any(l["type"] == "ride" for l in j["legs"])]
        if not js: return {"error": "no transit journey found"}
        fastest = min(js, key=lambda j: j["arrive"]); fewest = min(js, key=lambda j: (j["k"], j["arrive"])); cheapest = min(js, key=lambda j: (j["fare"], j["arrive"]))
        return {"fastest": fastest, "fewest": fewest, "cheapest": cheapest}
