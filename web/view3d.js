/* Cairo Microbus Map - 3D mode. Extruded buildings (MapLibre fill-extrusion over the shared vector tiles in
   web/tiles3d) plus a deck.gl overlay: routes stacked above the city, stops as columns sized by routes served,
   schedule-simulated vehicles for the chosen time of day, and the chosen journey as an arched 3D path.
   deck.gl is loaded only when 3D is first switched on. Needs window.CMM (app.js). */
(function () {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const DECK_SRC = 'vendor/deck.gl-9.0.38.min.js';
const TILES = new URL('tiles3d/', location.href).href + '{z}/{x}/{y}.pbf';   // new URL() would percent-encode the braces
const SPEEDUP = 45;                 // simulated seconds per real second
const BAND = { micro: [70, 150], bus: [170, 60], metro: [260, 0] };   // base height and spread (m) at zoom >= 14
const Z_JOURNEY = 340, COL_M_PER_ROUTE = 5;
const MICRO = new Set(['P_O_14', 'P_B_8', 'COOP', 'BOX']);

let C, map, S, on = false, orbit = false, overlay = null, deckP = null, raf = 0, orbitRaf = 0;
let paths = null, cols = null, veh = null, jr = null, k = 1, kPaths = 0, pathData = null, tSim = 0, tLast = 0, hasTiles = null, frame = 0;
const dark = () => C.theme() === 'dark';
const rgb = h => { h = h.replace('#', ''); const n = parseInt(h, 16); return [n >> 16, n >> 8 & 255, n & 255]; };
const hash = s => { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return ((h >>> 0) % 1000) / 1000; };
const grp = p => p.mode === 'metro' ? 'metro' : MICRO.has(p.agency) ? 'micro' : 'bus';
const kOf = z => Math.max(1, Math.min(6, Math.pow(2, 14 - z)));          // lift everything as the camera pulls back
const hud = () => $('#hud3d');

/* ---------- static data ---------- */
function build() {
  const D = S.data, best = new Map();
  D.patterns.forEach((p, i) => { const g = D.geom[p.id]; if (!g || g.length < 2) return; const km = p.cum_km[p.cum_km.length - 1] || 0; const b = best.get(p.route); if (!b || km > b.km) best.set(p.route, { p, g, km, i }); });
  const tph = new Map(); S.lines.features.forEach(f => tph.set(f.properties.id, f.properties.tph_peak || 1));
  paths = [...best.values()].map(({ p, g }) => { const G = grp(p), [z0, dz] = BAND[G]; return { xy: g, z: z0 + dz * hash(p.route), color: rgb(p.color), w: G === 'metro' ? 5 : Math.max(1, Math.min(4, .8 + (tph.get(p.id) || 1) / 8)), G, route: p.route }; });
  const zOfRoute = new Map(paths.map(p => [p.route, p.z]));
  /* stop columns: physical stops on a ~150 m grid, height = distinct routes */
  const cl = new Map();
  D.patterns.forEach(p => p.stops.forEach(i => { const s = D.stops[i], key = Math.round(s.lat / .0014) + '/' + Math.round(s.lon / .0016); let c = cl.get(key); if (!c) cl.set(key, c = { la: 0, lo: 0, n: 0, r: new Set(), seen: new Set(), metro: false }); if (!c.seen.has(i)) { c.seen.add(i); c.la += s.lat; c.lo += s.lon; c.n++; } c.r.add(p.route); if (p.mode === 'metro') c.metro = true; }));
  cols = [...cl.values()].map(c => ({ pos: [c.lo / c.n, c.la / c.n], routes: c.r.size, metro: c.metro }));
  buildVehicles(zOfRoute);
}
/* vehicles: one per scheduled departure still on the road, n = ceil(run time / headway) per pattern and hour */
function buildVehicles(zOfRoute) {
  const D = S.data, net = S.net, t = S.t, list = [];
  zOfRoute = zOfRoute || new Map(paths.map(p => [p.route, p.z]));
  D.patterns.forEach(p => {
    const g = D.geom[p.id]; if (!g || g.length < 2) return;
    const w = net.window(p, t); if (!w) return;                          // not running at this hour
    const run = Math.max(120, w.arr[w.arr.length - 1] - w.dep[0]), h = Math.max(60, w.h), n = Math.min(40, Math.ceil(run / h)), P = n * h;
    const cum = new Float32Array(g.length); let L = 0;
    for (let i = 1; i < g.length; i++) { L += Math.hypot((g[i][0] - g[i - 1][0]) * 96.4, (g[i][1] - g[i - 1][1]) * 110.6); cum[i] = L; }
    if (L <= 0) return;
    const ph = hash(p.id) * P, c = rgb(p.color), z = zOfRoute.get(p.route) ?? 100;
    for (let j = 0; j < n; j++) list.push({ g, cum, L, run, P, ph: ph + j * h, c, z });
  });
  veh = { list, pos: new Float32Array(list.length * 3), col: new Uint8Array(list.length * 4), hour: t };
  list.forEach((v, i) => { veh.col.set([v.c[0], v.c[1], v.c[2], 255], i * 4); });
  setHud();
}
function stepVehicles() {
  const { list, pos, col } = veh;
  for (let i = 0; i < list.length; i++) {
    const v = list[i], u = (tSim + v.ph) % v.P, f = Math.min(1, u / v.run), d = f * v.L, cum = v.cum;
    let lo = 0, hi = cum.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (cum[m] <= d) lo = m; else hi = m; }
    const s = (d - cum[lo]) / ((cum[hi] - cum[lo]) || 1), a = v.g[lo], b = v.g[hi];
    pos[i * 3] = a[0] + (b[0] - a[0]) * s; pos[i * 3 + 1] = a[1] + (b[1] - a[1]) * s; pos[i * 3 + 2] = v.z * k + 4;
    col[i * 4 + 3] = 255; if (u > v.run) pos[i * 3 + 2] = -1e5;          // waiting at the terminus for its next departure: parked out of view
  }
}
function setHud() {
  const h = hud(); if (!h || !veh) return;
  const hh = Math.floor(S.t / 3600) % 24, mm = Math.floor(S.t % 3600 / 60);
  h.innerHTML = `<b>${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}</b><span>${veh.list.length.toLocaleString('en-US')} simulated vehicles</span><small>Not live positions: no vehicle tracking exists for Cairo microbuses. Each dot is generated from a route's surveyed 2018-19 headway and run time. Height only separates overlapping routes; columns = routes per stop.${hasTiles === false ? ' Building tiles not found: see README.' : ''}</small>`;
}

/* ---------- journey as a 3D arch ---------- */
function buildJourney(feats) {
  jr = null; if (!feats || !feats.length) return;
  const rides = feats.filter(f => f.properties.k === 'ride'); if (!rides.length) return;
  const segs = rides.map(f => {
    const c = f.geometry.coordinates, cum = [0]; for (let i = 1; i < c.length; i++) cum.push(cum[i - 1] + Math.hypot((c[i][0] - c[i - 1][0]) * 96.4, (c[i][1] - c[i - 1][1]) * 110.6));
    const L = cum[cum.length - 1] || 1;
    return { c, cum, L, color: rgb(f.properties.color) };
  });
  jr = { segs, total: segs.reduce((a, s) => a + s.L, 0) };
}
/* each ride leg climbs from its boarding stop, cruises above the network and descends to the alighting stop; the climb lengthens as the camera pulls back */
const zf = (s, d) => { const ramp = Math.min(.5, .4 * k / s.L), f = d / s.L, e = Math.min(1, Math.min(f, 1 - f) / ramp); return e * e * (3 - 2 * e); };
const jPath = s => s.c.map((p, i) => [p[0], p[1], 6 + zf(s, s.cum[i]) * Z_JOURNEY * k]);
function jDot() {
  if (!jr) return [];
  let d = ((tSim / SPEEDUP) % 9) / 9 * jr.total;
  for (const s of jr.segs) {
    if (d <= s.L) { let i = 1; while (i < s.cum.length - 1 && s.cum[i] < d) i++; const f = (d - s.cum[i - 1]) / ((s.cum[i] - s.cum[i - 1]) || 1), a = s.c[i - 1], b = s.c[i], z = zf(s, d); return [{ pos: [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, 6 + z * Z_JOURNEY * k], color: s.color }]; }
    d -= s.L;
  }
  return [];
}

/* ---------- deck layers ---------- */
function layers() {
  const d = dark(), dim = !!jr, L = [];
  if (kPaths !== k || !pathData) { pathData = paths.map(p => ({ ...p, path: p.xy.map(c => [c[0], c[1], p.z * k]) })); kPaths = k; }
  const a = dim ? 55 : (d ? 215 : 200);
  L.push(new deck.ColumnLayer({ id: 'd3-cols', data: cols, diskResolution: 6, radius: 16, radiusUnits: 'meters', extruded: true, getPosition: c => c.pos, getElevation: c => c.routes * COL_M_PER_ROUTE, elevationScale: Math.min(k, 4),
    getFillColor: c => c.metro ? (d ? [245, 247, 250, 235] : [28, 26, 22, 235]) : (d ? [255, 190 + Math.min(50, c.routes), 120 + Math.min(110, c.routes * 3), 150] : [150, Math.max(40, 96 - c.routes * 2), 30, 150]),
    material: { ambient: .55, diffuse: .6, shininess: 12 }, opacity: dim ? .3 : 1, updateTriggers: { getFillColor: d }, parameters: { depthTest: true } }));
  L.push(new deck.PathLayer({ id: 'd3-routes', data: pathData, getPath: p => p.path, getColor: p => [p.color[0], p.color[1], p.color[2], p.G === 'metro' && !dim ? 255 : a], getWidth: p => p.w, widthUnits: 'pixels', widthMinPixels: 1, capRounded: true, jointRounded: true, billboard: true, updateTriggers: { getColor: a } }));
  if (veh && veh.list.length && !dim) {
    const data = { length: veh.list.length, attributes: { getPosition: { value: veh.pos, size: 3 }, getLineColor: { value: veh.col, size: 4, normalized: true } } };
    L.push(new deck.ScatterplotLayer({ id: 'd3-veh', data, radiusUnits: 'pixels', getRadius: 4.2, billboard: true, stroked: true, lineWidthUnits: 'pixels', getLineWidth: 1.6, getFillColor: d ? [255, 255, 255, 255] : [20, 17, 12, 255], updateTriggers: { getFillColor: d } }));
  }
  if (jr) {
    const casing = d ? [255, 255, 255, 255] : [20, 17, 12, 255], ink = d ? [12, 16, 22, 255] : [255, 255, 255, 255];
    const risers = jr.segs.flatMap(s => [s.c[0], s.c[s.c.length - 1]]).map(p => ({ path: [[p[0], p[1], 0], [p[0], p[1], 6]] }));
    L.push(new deck.PathLayer({ id: 'd3-j-case', data: jr.segs, getPath: jPath, getColor: casing, getWidth: 11, widthUnits: 'pixels', capRounded: true, jointRounded: true, billboard: true, updateTriggers: { getPath: k, getColor: d } }));
    L.push(new deck.PathLayer({ id: 'd3-j', data: jr.segs, getPath: jPath, getColor: s => s.color, getWidth: 7, widthUnits: 'pixels', capRounded: true, jointRounded: true, billboard: true, updateTriggers: { getPath: k } }));
    L.push(new deck.ScatterplotLayer({ id: 'd3-j-ends', data: risers, getPosition: r => r.path[1], radiusUnits: 'pixels', getRadius: 6, getFillColor: ink, stroked: true, lineWidthUnits: 'pixels', getLineWidth: 3, getLineColor: casing, billboard: true, updateTriggers: { getFillColor: d, getLineColor: d } }));
    L.push(new deck.ScatterplotLayer({ id: 'd3-j-dot', data: jDot(), getPosition: p => p.pos, radiusUnits: 'pixels', getRadius: 9, getFillColor: casing, stroked: true, lineWidthUnits: 'pixels', getLineWidth: 3, getLineColor: p => p.color, billboard: true, updateTriggers: { getPosition: frame } }));
  }
  return L;
}
function render() { if (!overlay || !paths) return; k = kOf(map.getZoom()); overlay.setProps({ layers: layers() }); }
function tick(t) {
  if (!on) return; raf = requestAnimationFrame(tick);
  const dt = Math.min(100, t - (tLast || t)); tLast = t;
  if (document.hidden) return;
  tSim += dt / 1000 * SPEEDUP; frame++;
  if (veh) stepVehicles();
  render();
}

/* ---------- buildings ---------- */
function addBuildings() {
  if (map.getLayer('bld-3d')) return;
  if (!map.getSource('bld')) map.addSource('bld', { type: 'vector', tiles: [TILES], minzoom: 12, maxzoom: 14, bounds: [30.8048, 29.8401, 31.8569, 30.3524], attribution: 'Buildings: GlobalBuildingAtlas (TUM), heights estimated' });
  map.addLayer({ id: 'bld-3d', type: 'fill-extrusion', source: 'bld', 'source-layer': 'buildings', minzoom: 12, paint: { 'fill-extrusion-height': ['get', 'h'], 'fill-extrusion-base': 0, 'fill-extrusion-vertical-gradient': true } }, map.getLayer('hl-case') ? 'hl-case' : undefined);
  paintBuildings();
}
function paintBuildings() {
  if (!map.getLayer('bld-3d')) return; const d = dark();
  map.setPaintProperty('bld-3d', 'fill-extrusion-color', d ? ['interpolate', ['linear'], ['get', 'h'], 3, '#2a333f', 12, '#3b4757', 30, '#56667c', 80, '#8da0b8'] : ['interpolate', ['linear'], ['get', 'h'], 3, '#f4efe4', 12, '#e4dac6', 30, '#cdbd9e', 80, '#a58f68']);
  map.setPaintProperty('bld-3d', 'fill-extrusion-opacity', d ? .88 : .9);
}
async function checkTiles() {
  if (hasTiles !== null) return hasTiles;
  try { const r = await fetch(new URL('tiles3d/tiles.json', location.href)); hasTiles = r.ok; } catch (e) { hasTiles = false; }
  setHud(); return hasTiles;
}
function loadDeck() {
  if (window.deck && window.deck.MapboxOverlay) return Promise.resolve();
  return deckP || (deckP = new Promise((res, rej) => { const s = document.createElement('script'); s.src = DECK_SRC; s.onload = () => res(); s.onerror = () => { deckP = null; rej(new Error('deck.gl failed to load')); }; document.head.appendChild(s); }));
}

/* ---------- mode switches ---------- */
function view3dPad() { return C.MOBILE() ? { top: 150, bottom: S.sheet === 'peek' ? 200 : Math.round(innerHeight * .52) + 10, left: 10, right: 10 } : { left: 440, top: 40, right: 40, bottom: 40 }; }
async function set3D(v, opt = {}) {
  if (v === on) return; const btn = $('#d3-btn');
  if (v) {
    btn.classList.add('busy');
    try { await loadDeck(); } catch (e) { console.error(e); btn.classList.remove('busy'); return; }
    btn.classList.remove('busy');
    on = true; S.d3 = true; if (!paths) build(); else if (veh.hour !== S.t) buildVehicles();
    map.setMaxPitch(72); map.dragRotate.enable(); map.touchZoomRotate.enableRotation(); map.touchPitch.enable();
    addBuildings(); checkTiles();
    if (!overlay) { overlay = new deck.MapboxOverlay({ interleaved: true, layers: [] }); map.addControl(overlay); }
    buildJourney(S.routeFeats);
    C.paintTheme(); tLast = 0; cancelAnimationFrame(raf);
    if (C.REDUCED) { stepVehicles(); render(); } else raf = requestAnimationFrame(tick);   /* reduced motion: a still frame, no animation */
    if (!opt.silent) flyIn();
  } else {
    on = false; S.d3 = false; setOrbit(false); cancelAnimationFrame(raf);
    if (overlay) overlay.setProps({ layers: [] });
    if (map.getLayer('bld-3d')) map.removeLayer('bld-3d');
    map.dragRotate.disable(); map.touchZoomRotate.disableRotation();
    C.paintTheme();
    map.easeTo({ pitch: 0, bearing: 0, duration: C.REDUCED ? 0 : 1000, essential: true });
  }
  btn.setAttribute('aria-pressed', on); btn.classList.toggle('on', on);
  $('#orbit-btn').hidden = !on; hud().hidden = !on;
  document.documentElement.dataset.d3 = on ? '1' : '0';
}
function flyIn() {
  const dur = C.REDUCED ? 0 : 1800;
  if (S.routeFeats && S.routeFeats.length && S.res) {
    const b = new maplibregl.LngLatBounds(); S.routeFeats.forEach(f => (f.geometry.type === 'Point' ? [f.geometry.coordinates] : f.geometry.coordinates).forEach(c => b.extend(c)));
    map.fitBounds(b, { padding: view3dPad(), pitch: 60, bearing: -24, duration: dur, maxZoom: 14.5, essential: true });
  } else map.easeTo({ pitch: 60, bearing: -24, zoom: Math.max(map.getZoom(), 12.8), center: map.getZoom() < 12 ? [31.243, 30.05] : map.getCenter(), padding: view3dPad(), duration: dur, essential: true });
}
function setOrbit(v) {
  orbit = v && on; const b = $('#orbit-btn'); b.setAttribute('aria-pressed', orbit); b.classList.toggle('on', orbit);
  cancelAnimationFrame(orbitRaf); if (!orbit) return;
  let last = performance.now();
  const step = t => { if (!orbit) return; const dt = Math.min(64, t - last); last = t; map.setBearing((map.getBearing() + dt * .006) % 360); orbitRaf = requestAnimationFrame(step); };
  orbitRaf = requestAnimationFrame(step);
}

function init() {
  C = window.CMM; map = C.map; S = C.S;
  $('#d3-btn').addEventListener('click', () => set3D(!on));
  $('#orbit-btn').addEventListener('click', () => setOrbit(!orbit));
  ['dragstart', 'wheel', 'touchstart'].forEach(ev => map.on(ev, () => orbit && setOrbit(false)));
  document.addEventListener('cmm:theme', () => { if (on) { paintBuildings(); render(); } });
  map.on('zoomend', () => { if (on && C.REDUCED) render(); });
  document.addEventListener('cmm:time', () => { if (on && paths) buildVehicles(); });
  document.addEventListener('cmm:route', e => { if (!on) return; const d = e.detail || {}; buildJourney(d.feats); render(); if (d.feats && d.feats.length && d.fit) flyIn(); });
  window.CMM.set3D = set3D; window.CMM.setOrbit = setOrbit;
  const q = new URLSearchParams(location.search);
  if (q.get('view') === '3d') set3D(true).then(() => { if (q.get('orbit') === '1') setOrbit(true); });
}
if (window.CMM) init(); else document.addEventListener('cmm:ready', init, { once: true });
})();
