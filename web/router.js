// Frequency-based RAPTOR (expected wait). Twin of src/router.py. Works in browser (window.Router) and node (module.exports).
(function (root) {
  const WALK_MS = 1.25, DETOUR = 1.3, MAX_ACCESS = 800, MAX_XFER = 400, MAX_WAIT = 1800, K = 4;
  // Fares: twin of src/common.py (sources in docs/DATA_SOURCES.md). CTA bus and mass-transit minibus: official flat fares (10 Mar 2026).
  // Metro: official tiers (27 Mar 2026), one ticket across line changes. Microbus and the rest: MODELLED for the distance ridden.
  const FLAT_FARE = { CTA: 13, CTA_M: 19 }, MICRO_A = 4.5, MICRO_B = 0.6, MICRO_MIN = 8, MICRO_MAX = 20.5;
  const microbusFare = km => Math.min(MICRO_MAX, Math.max(MICRO_MIN, Math.round((MICRO_A + MICRO_B * km) * 2) / 2));
  const busFare = (agency, km) => FLAT_FARE[agency] || microbusFare(km);
  const metroFare = n => n <= 9 ? 10 : n <= 16 ? 12 : n <= 23 ? 15 : 20;
  const priceLegs = (legs, pats) => {
    let total = 0, chain = null;
    for (const l of legs) {
      if (l.type !== "ride") continue; const p = pats[l.pattern];
      if (p.mode === "metro") {
        const n = Math.abs(l.apos - l.bpos);
        if (!chain) { chain = [l, n]; l.fare = metroFare(n); }
        else { chain[1] += n; total -= chain[0].fare; chain[0].fare = metroFare(chain[1]); l.fare = 0; l.sameTicket = true; }
        total += chain[0].fare;
      } else { chain = null; l.fare = busFare(p.agency, p.cum_km[l.apos] - p.cum_km[l.bpos]); total += l.fare; }
    }
    return total;
  };
  class Net {
    constructor(n) {
      this.stops = n.stops; this.pats = n.patterns; const N = n.stops.length;
      this.kx = 111.32 * Math.cos(30.05 * Math.PI / 180);
      this.x = new Float64Array(N); this.y = new Float64Array(N);
      n.stops.forEach((s, i) => { this.x[i] = s.lon * this.kx * 1000; this.y[i] = s.lat * 110.57 * 1000; });
      // grid index (500 m cells)
      this.cell = 500; this.grid = new Map();
      for (let i = 0; i < N; i++) { const k = Math.floor(this.x[i] / this.cell) + "," + Math.floor(this.y[i] / this.cell); (this.grid.get(k) || this.grid.set(k, []).get(k)).push(i); }
      this.xfer = Array.from({ length: N }, () => []);
      for (let i = 0; i < N; i++) for (const j of this.near(this.x[i], this.y[i], MAX_XFER / DETOUR)) if (j !== i) this.xfer[i].push([j, Math.hypot(this.x[i] - this.x[j], this.y[i] - this.y[j]) * DETOUR / WALK_MS]);
      this.sp = new Map();
      this.pats.forEach((p, pi) => p.stops.forEach((s, k) => { if (!this.sp.has(s)) this.sp.set(s, []); this.sp.get(s).push([pi, k]); }));
    }
    near(x, y, r) {
      const out = [], c = this.cell, r2 = r * r;
      for (let cx = Math.floor((x - r) / c); cx <= Math.floor((x + r) / c); cx++) for (let cy = Math.floor((y - r) / c); cy <= Math.floor((y + r) / c); cy++) {
        const L = this.grid.get(cx + "," + cy); if (!L) continue;
        for (const j of L) if ((this.x[j] - x) ** 2 + (this.y[j] - y) ** 2 <= r2) out.push(j);
      }
      return out;
    }
    access(lat, lon, maxd = MAX_ACCESS) {
      const x = lon * this.kx * 1000, y = lat * 110.57 * 1000;
      return this.near(x, y, maxd / DETOUR).map(j => [j, Math.hypot(this.x[j] - x, this.y[j] - y) * DETOUR / WALK_MS]);
    }
    window(p, t) { for (const w of p.wins) if (w.s <= t && t < w.e) return w; return null; }
    legFare(p, i, j) { return p.mode === "metro" ? metroFare(Math.abs(j - i)) : busFare(p.agency, p.cum_km[j] - p.cum_km[i]); }
    run(origins, t0, kmax = K) {
      const N = this.stops.length, INF = 1e12, tau = [], par = [];
      for (let k = 0; k <= kmax; k++) { tau.push(new Float64Array(N).fill(INF)); par.push(new Map()); }
      const best = new Float64Array(N).fill(INF); let marked = new Set();
      for (const [s, w] of origins) if (t0 + w < tau[0][s]) { tau[0][s] = t0 + w; par[0].set(s, ["access", null, w]); }
      for (let s = 0; s < N; s++) if (tau[0][s] < INF) { best[s] = tau[0][s]; marked.add(s); }
      for (let k = 1; k <= kmax; k++) {
        tau[k].set(tau[k - 1]); const newm = new Set(), seen = new Map();
        for (const s of marked) for (const [pi, pos] of (this.sp.get(s) || [])) if (!seen.has(pi) || pos < seen.get(pi)) seen.set(pi, pos);
        for (const [pi, pos0] of seen) {
          const p = this.pats[pi], st = p.stops; let X = null, cur = null, bp = 0;
          for (let pos = pos0; pos < st.length; pos++) {
            const s = st[pos];
            if (cur) { const a = X + cur.arr[pos]; if (a < best[s] && a < tau[k][s]) { tau[k][s] = a; best[s] = a; newm.add(s); par[k].set(s, ["ride", pi, bp, pos]); } }
            const t = tau[k - 1][s];
            if (t < INF) { const w = this.window(p, t); if (w) { const xn = t + Math.min(w.h / 2, MAX_WAIT) - w.dep[pos]; if (X === null || xn < X) { X = xn; cur = w; bp = pos; } } }
          }
        }
        const ra = [...newm].map(s => [s, tau[k][s]]);
        for (const [s, ts] of ra) for (const [j, wt] of this.xfer[s]) { const a = ts + wt; if (a < best[j] && a < tau[k][j]) { tau[k][j] = a; best[j] = a; newm.add(j); par[k].set(j, ["walk", s, wt]); } }
        marked = newm; if (!marked.size) break;
      }
      return { tau, par };
    }
    journey(R, k, dest, t0) {
      let bs = null, bt = 1e12;
      for (const [s, w] of dest) if (R.tau[k][s] + w < bt) { bt = R.tau[k][s] + w; bs = s; }
      if (bs === null || bt >= 1e11) return null;
      const legs = []; let s = bs, kk = k, g = 0;
      while (g++ < 50) {
        const pr = R.par[kk].get(s); if (!pr) break;
        if (pr[0] === "access") { legs.push({ type: "walk", to: s, sec: pr[2] }); break; }
        if (pr[0] === "walk") { legs.push({ type: "walk", from: pr[1], to: s, sec: pr[2] }); s = pr[1]; continue; }
        const [, pi, bp, ap] = pr, p = this.pats[pi];
        legs.push({ type: "ride", pattern: pi, from: p.stops[bp], to: s, bpos: bp, apos: ap }); s = p.stops[bp]; kk--;
      }
      legs.reverse();
      return { k, arrive: bt, legs, fare: priceLegs(legs, this.pats), destStop: bs };
    }
    plan(o, d, t0) {
      const oa = this.access(o[0], o[1]), da = this.access(d[0], d[1]);
      if (!oa.length || !da.length) return { error: "No stop within an 800 m walk of origin or destination" };
      const R = this.run(oa, t0); let js = [];
      for (let k = 0; k <= K; k++) { const j = this.journey(R, k, da, t0); if (j && j.legs.some(l => l.type === "ride")) js.push(j); }
      if (!js.length) return { error: "No transit journey found" };
      const by = f => js.reduce((a, b) => f(b) < f(a) ? b : a);
      return { fastest: by(j => j.arrive), fewest: by(j => j.k * 1e7 + j.arrive), cheapest: by(j => j.fare * 1e7 + j.arrive) };
    }
  }
  const api = { Net, microbusFare, busFare, metroFare, priceLegs };
  if (typeof module !== "undefined") module.exports = api; else root.Router = api;
})(typeof window !== "undefined" ? window : globalThis);
