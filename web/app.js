/* Cairo Microbus Map - front-end. MapLibre GL + window.Router (RAPTOR). */
(function () {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MOBILE = () => matchMedia('(max-width:720px)').matches;
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;

const AG = {
  P_O_14: { label: 'Orange microbus', g: 'micro' }, P_B_8: { label: '8-seat microbus', g: 'micro' },
  COOP: { label: 'Coop minibus', g: 'micro' }, BOX: { label: 'Box paratransit', g: 'micro' },
  CTA: { label: 'CTA bus', g: 'bus' }, CTA_M: { label: 'CTA minibus', g: 'bus' }, MM: { label: 'Mwasalat Misr bus', g: 'bus' },
  NAT_METRO: { label: 'Metro', g: 'metro' }
};
const MICRO = Object.keys(AG).filter(k => AG[k].g === 'micro');
const DEMOS = [
  { a: [30.0131, 31.2089], b: [30.0731, 31.3458], an: 'Giza Square', bn: 'City Stars, Nasr City' },
  { a: [29.8488, 31.3342], b: [30.0910, 31.3220], an: 'Helwan', bn: 'Heliopolis' }
];
const S = { net: null, data: null, lines: null, A: null, B: null, t: 28800, mode: 'fastest', res: null, inspect: false, pinned: null, sheet: 'peek', desert: false, gaps: false };
const mk = {};
let map, ready = false;

/* ---------- helpers ---------- */
const hav = (a, b) => { const R = 6371000, r = Math.PI / 180, dLa = (b[0] - a[0]) * r, dLo = (b[1] - a[1]) * r; const x = Math.sin(dLa / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin(dLo / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); };
const hhmm = s => { s = Math.round(s / 60) * 60; const h = Math.floor(s / 3600) % 24, m = Math.floor(s % 3600 / 60); return String(h).padStart(2, '0') + ':' + String(m).padStart(2, '0'); };
const mins = s => Math.max(1, Math.round(s / 60));
const egp = f => (Math.round(f * 2) / 2).toFixed(f % 1 ? 1 : 0);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const isAr = s => /[؀-ۿ]/.test(s);
const ink = hex => { const n = parseInt(hex.replace('#', ''), 16), r = n >> 16, g = n >> 8 & 255, b = n & 255; return (r * .299 + g * .587 + b * .114) > 150 ? '#14110c' : '#ffffff'; };
const theme = () => document.documentElement.dataset.theme;
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function countUp(el, to, fmt = v => Math.round(v), dur = 700) {
  if (REDUCED || isNaN(to)) { el.textContent = fmt(to); return; }
  const t0 = performance.now();
  (function f(t) { const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3); el.textContent = fmt(to * e); if (p < 1) requestAnimationFrame(f); })(t0);
}
const ICON = {
  walk: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="13" cy="4" r="1.6"/><path d="M9 21l2-6 3 2v4M11 15l-1-5 4-2 2 4 3 1M10 10l-3 3"/></svg>',
  bus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="16" height="15" rx="3"/><path d="M4 11h16M8 21v-3M16 21v-3"/><circle cx="8" cy="14.5" r=".6" fill="currentColor"/><circle cx="16" cy="14.5" r=".6" fill="currentColor"/></svg>',
  metro: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3" width="14" height="14" rx="4"/><path d="M5 11h14M8 21l2-4M16 21l-2-4"/></svg>',
  flag: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 21V4M5 4h12l-2 4 2 4H5"/></svg>',
  swap: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4v16M7 20l-3-3M7 20l3-3M17 20V4M17 4l-3 3M17 4l3 3"/></svg>',
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  moon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 13A9 9 0 1111 3a7 7 0 0010 10z"/></svg>'
};

/* ---------- theme ---------- */
function applyTheme(t, persist) {
  document.documentElement.dataset.theme = t;
  if (persist) try { localStorage.setItem('cmm-theme', t); } catch (e) {}
  const b = $('#theme'); b.innerHTML = t === 'dark' ? ICON.sun : ICON.moon;
  b.setAttribute('aria-label', t === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
  document.querySelector('meta[name=theme-color]').content = t === 'dark' ? '#0c1016' : '#f5f1e8';
  if (ready) paintTheme();
  document.dispatchEvent(new CustomEvent('cmm:theme', { detail: t }));
}
$('#theme').addEventListener('click', () => applyTheme(theme() === 'dark' ? 'light' : 'dark', true));
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', e => { let s = null; try { s = localStorage.getItem('cmm-theme'); } catch (_) {} if (!s) applyTheme(e.matches ? 'dark' : 'light'); });
$('#swap').innerHTML = ICON.swap;

/* ---------- tabs ---------- */
function selectTab(id) {
  $$('.tabs [role=tab]').forEach(t => { const on = t.id === 'tab-' + id; t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1; });
  $$('.pane').forEach(p => p.hidden = p.id !== 'pane-' + id);
  if (id === 'insights') animateBars();
  S.tab = id; if (ready) paintTheme();
  document.dispatchEvent(new CustomEvent('cmm:tab', { detail: id }));
}
$$('.tabs [role=tab]').forEach((t, i, all) => {
  t.addEventListener('click', () => { selectTab(t.id.slice(4)); if (MOBILE() && S.sheet === 'peek') setSheet('half'); });
  t.addEventListener('keydown', e => { const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (d) { const n = all[(i + d + all.length) % all.length]; n.focus(); n.click(); } });
});

/* ---------- bottom sheet ---------- */
const panel = $('#panel');
const sheetH = () => panel.getBoundingClientRect().height || innerHeight * .88;
const offs = () => { const H = innerHeight * .88; return { full: 0, half: H - innerHeight * .52, peek: H - 190 }; };
function setSheet(name, instant) {
  if (!MOBILE()) { panel.style.removeProperty('--off'); panel.style.removeProperty('--hid'); return; }
  S.sheet = name; const o = offs()[name];
  if (instant) panel.classList.add('dragging');
  panel.style.setProperty('--off', o + 'px'); $('#body').style.setProperty('--hid', o + 'px');
  if (instant) requestAnimationFrame(() => panel.classList.remove('dragging'));
}
(function sheetDrag() {
  const h = $('#handle'), hdr = $('.brand'); let y0 = 0, o0 = 0, drag = false, moved = 0, tm = 0;
  const down = e => { if (!MOBILE() || e.target.closest('button')) return; drag = true; y0 = e.clientY; moved = 0; o0 = offs()[S.sheet]; panel.classList.add('dragging'); e.currentTarget.setPointerCapture(e.pointerId); };
  const move = e => { if (!drag) return; const dy = e.clientY - y0; moved = Math.abs(dy); const o = Math.max(0, Math.min(offs().peek, o0 + dy)); panel.style.setProperty('--off', o + 'px'); };
  const up = e => { if (!drag) return; drag = false; panel.classList.remove('dragging'); const cur = parseFloat(panel.style.getPropertyValue('--off')) || 0, O = offs(); const dy = e.clientY - y0;
    if (moved < 6) { setSheet(S.sheet === 'peek' ? 'half' : S.sheet === 'half' ? 'full' : 'peek'); return; }
    let best = 'peek', bd = 1e9; for (const k in O) { const d = Math.abs(O[k] - cur + (k === (dy < 0 ? 'x' : 'y') ? 0 : 0)); if (d < bd) { bd = d; best = k; } }
    setSheet(best); };
  [h, hdr].forEach(el => { el.addEventListener('pointerdown', down); el.addEventListener('pointermove', move); el.addEventListener('pointerup', up); el.addEventListener('pointercancel', up); });
  h.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSheet(S.sheet === 'peek' ? 'half' : S.sheet === 'half' ? 'full' : 'peek'); } });
  addEventListener('resize', () => setSheet(S.sheet, true));
})();

/* ---------- boot ---------- */
const loaderText = t => $('#loader-text').textContent = t;
applyTheme(theme());
buildMap();
Promise.all([
  fetch('data/network.json').then(r => r.json()),
  fetch('data/lines.geojson').then(r => r.json())
]).then(([net, lines]) => {
  S.data = net; S.lines = lines;
  loaderText('Building router...');
  setTimeout(() => {
    S.net = new Router.Net(net);
    buildStopIndex(); buildKpis(); buildLegend(); buildToggles(); buildOperatorBars();
    const go = () => { addDataLayers(); finishBoot(); };
    if (map.loaded() || map.isStyleLoaded()) go(); else map.once('load', go);
  }, 30);
}).catch(err => { console.error(err); loaderText('Could not load data. Serve this folder over HTTP.'); });

function finishBoot() {
  ready = true; document.body.classList.add('ready');
  $('#loader').classList.add('done');
  paintTheme(); setSheet('peek', true);
  tryOptional();
  window.CMM = { map, S, css, theme, setSheet, selectTab, setTime, paintTheme, MOBILE, REDUCED, esc };
  document.dispatchEvent(new CustomEvent('cmm:ready'));
  const core = new maplibregl.LngLatBounds([31.08, 29.90], [31.50, 30.16]);
  map.fitBounds(core, { padding: MOBILE() ? { top: 80, bottom: 230, left: 6, right: 6 } : { left: 440, top: 60, right: 30, bottom: 30 }, duration: REDUCED ? 0 : 2200, maxZoom: 12 });
  const q = new URLSearchParams(location.search); if (q.has('demo')) runDemo(+q.get('demo'));
}

/* ---------- map ---------- */
function buildMap() {
  const T = v => [`https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/${v}/MapServer/tile/{z}/{y}/{x}`];
  const attr = 'Tiles &copy; <a href="https://www.esri.com">Esri</a> &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors';
  const src = (v, a) => ({ type: 'raster', tiles: T(v), tileSize: 256, maxzoom: 16, attribution: a || '' });
  const vis = (id, s, v) => ({ id, type: 'raster', source: s, layout: { visibility: v ? 'visible' : 'none' } });
  map = new maplibregl.Map({
    container: 'map', center: [31.27, 30.03], zoom: MOBILE() ? 8.6 : 9.6, minZoom: 7, maxZoom: 18, attributionControl: false, dragRotate: false, pitchWithRotate: false,
    style: { version: 8, sources: { light: src('World_Light_Gray_Base', attr), lightref: src('World_Light_Gray_Reference'), dark: src('World_Dark_Gray_Base', attr), darkref: src('World_Dark_Gray_Reference') },
      layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#e9e4d8' } }, vis('base-light', 'light', 1), { ...vis('base-dark', 'dark'), paint: { 'raster-brightness-max': .62, 'raster-contrast': .1 } }, vis('ref-light', 'lightref', 1), vis('ref-dark', 'darkref')] }
  });
  map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right');
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
  map.touchZoomRotate.disableRotation();
  map.on('click', onMapClick);
  map.on('mousemove', onMapHover);
  map.on('mouseout', () => { if (!S.pinned) hideCard(); });
}

const W = ['interpolate', ['linear'], ['get', 'tph_peak'], 0, 1, 3, 1.7, 8, 2.8, 20, 4.8, 40, 7.5];
const widthExpr = ['interpolate', ['linear'], ['zoom'], 9, ['*', .55, W], 12, ['*', 1, W], 16, ['*', 2.3, W]];
function addDataLayers() {
  map.addSource('lines', { type: 'geojson', data: S.lines, tolerance: .00008 });
  const notMetro = ['!=', ['get', 'mode'], 'metro'];
  const micro = ['in', ['get', 'agency'], ['literal', MICRO]];
  const common = { type: 'line', source: 'lines', layout: { 'line-cap': 'round', 'line-join': 'round', 'line-sort-key': ['-', 0, ['get', 'tph_peak']] } };
  map.addLayer({ ...common, id: 'l-bus', filter: ['all', notMetro, ['!', micro]], paint: { 'line-color': ['get', 'color'], 'line-width': widthExpr, 'line-opacity': .5 } });
  map.addLayer({ ...common, id: 'l-micro', filter: ['all', notMetro, micro], paint: { 'line-color': ['get', 'color'], 'line-width': widthExpr, 'line-opacity': .55 } });
  map.addLayer({ ...common, id: 'l-metro-case', filter: ['==', ['get', 'mode'], 'metro'], paint: { 'line-color': '#14110c', 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 5, 12, 10, 16, 18], 'line-opacity': .95 } });
  map.addLayer({ ...common, id: 'l-metro', filter: ['==', ['get', 'mode'], 'metro'], paint: { 'line-color': ['get', 'color'], 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 2.5, 12, 6, 16, 12] } });
  /* metro stations */
  const ms = new Map(); S.data.patterns.forEach(p => p.mode === 'metro' && p.stops.forEach(i => { const s = S.data.stops[i]; ms.set(s.n, { type: 'Feature', properties: { n: s.n }, geometry: { type: 'Point', coordinates: [s.lon, s.lat] } }); }));
  S.metroStations = ms.size;
  map.addSource('metro-st', { type: 'geojson', data: { type: 'FeatureCollection', features: [...ms.values()] } });
  map.addLayer({ id: 'l-metro-st', type: 'circle', source: 'metro-st', minzoom: 10, paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 10, 2.5, 14, 6, 17, 9], 'circle-color': '#fff', 'circle-stroke-color': '#14110c', 'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 10, 1.2, 14, 2.5] } });
  /* stops */
  map.addSource('stops', { type: 'geojson', data: { type: 'FeatureCollection', features: S.data.stops.map(s => ({ type: 'Feature', properties: { n: s.n }, geometry: { type: 'Point', coordinates: [s.lon, s.lat] } })) } });
  map.addLayer({ id: 'l-stops', type: 'circle', source: 'stops', minzoom: 13, paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 13, 1.8, 16, 4.2], 'circle-color': '#fff', 'circle-stroke-color': '#3b3a36', 'circle-stroke-width': 1.1, 'circle-opacity': ['interpolate', ['linear'], ['zoom'], 13, 0, 13.6, 1], 'circle-stroke-opacity': ['interpolate', ['linear'], ['zoom'], 13, 0, 13.6, 1] } });
  /* highlight */
  const none = ['==', ['get', 'id'], ''];
  map.addLayer({ id: 'hl-case', type: 'line', source: 'lines', filter: none, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#fff', 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 5, 14, 10, 17, 16], 'line-opacity': .95 } });
  map.addLayer({ id: 'hl', type: 'line', source: 'lines', filter: none, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['get', 'color'], 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 3, 14, 6, 17, 10] } });
  /* route */
  map.addSource('route', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
  map.addLayer({ id: 'r-case', type: 'line', source: 'route', filter: ['==', ['get', 'k'], 'ride'], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#fff', 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 8, 14, 13, 17, 20], 'line-opacity': 0, 'line-opacity-transition': { duration: 600 } } });
  map.addLayer({ id: 'r-line', type: 'line', source: 'route', filter: ['==', ['get', 'k'], 'ride'], layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': ['get', 'color'], 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 5, 14, 8, 17, 13], 'line-opacity': 0, 'line-opacity-transition': { duration: 600 } } });
  map.addLayer({ id: 'r-flow', type: 'line', source: 'route', filter: ['==', ['get', 'k'], 'ride'], layout: { 'line-cap': 'butt', 'line-join': 'round' }, paint: { 'line-color': '#fff', 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 1.6, 14, 2.6, 17, 4], 'line-dasharray': [0, 4, 3], 'line-opacity': 0, 'line-opacity-transition': { duration: 600 } } });
  map.addLayer({ id: 'r-walk', type: 'line', source: 'route', filter: ['==', ['get', 'k'], 'walk'], layout: { 'line-cap': 'round' }, paint: { 'line-color': '#3b3a36', 'line-width': 4, 'line-dasharray': [.1, 2], 'line-opacity': 0 } });
  map.addLayer({ id: 'r-walk-b', type: 'line', source: 'route', filter: ['==', ['get', 'k'], 'walk'], layout: { 'line-cap': 'round' }, paint: { 'line-color': '#fff', 'line-width': 7, 'line-opacity': 0 } }, 'r-walk');
  map.addLayer({ id: 'r-pts', type: 'circle', source: 'route', filter: ['==', ['get', 'k'], 'pt'], paint: { 'circle-radius': 6, 'circle-color': '#fff', 'circle-stroke-color': '#14110c', 'circle-stroke-width': 3 } });
  map.on('mousemove', 'l-stops', () => {});
  startFlow();
}
const ALL_LINES = ['l-bus', 'l-micro'];
function paintTheme() {
  const d = theme() === 'dark';
  map.setLayoutProperty('base-light', 'visibility', d ? 'none' : 'visible');
  map.setLayoutProperty('base-dark', 'visibility', d ? 'visible' : 'none');
  map.setLayoutProperty('ref-light', 'visibility', d ? 'none' : 'visible');
  map.setLayoutProperty('ref-dark', 'visibility', d ? 'visible' : 'none');
  map.setPaintProperty('bg', 'background-color', d ? '#0f1217' : '#e9e4d8');
  if (!map.getLayer('l-bus')) return;
  const dim = !!S.res || S.tab === 'evidence' || S.d3;   /* in 3D the flat lines stay as a faint ground trace */
  map.setPaintProperty('l-bus', 'line-opacity', (d ? .62 : .5) * (dim ? .3 : 1));
  map.setPaintProperty('l-micro', 'line-opacity', (d ? .72 : .58) * (dim ? .3 : 1));
  if (S.res && S.res.fastest) routeOpacity();
  map.setPaintProperty('l-metro-case', 'line-color', d ? '#f4f6f9' : '#14110c');
  map.setPaintProperty('l-metro-case', 'line-opacity', S.d3 ? .18 : .95); map.setPaintProperty('l-metro', 'line-opacity', S.d3 ? .4 : 1);
  map.setPaintProperty('l-metro-st', 'circle-stroke-color', d ? '#0c1016' : '#14110c');
  map.setPaintProperty('l-stops', 'circle-color', d ? '#1c232d' : '#fff');
  map.setPaintProperty('l-stops', 'circle-stroke-color', d ? '#c7ced9' : '#3b3a36');
  map.setPaintProperty('r-case', 'line-color', d ? '#0c1016' : '#fff');
  map.setPaintProperty('r-walk', 'line-color', d ? '#f4f6f9' : '#3b3a36');
  map.setPaintProperty('r-walk-b', 'line-color', d ? '#0c1016' : '#fff');
  map.setPaintProperty('r-pts', 'circle-color', d ? '#0c1016' : '#fff');
  map.setPaintProperty('r-pts', 'circle-stroke-color', d ? '#fff' : '#14110c');
  map.setPaintProperty('hl-case', 'line-color', d ? '#fff' : '#14110c');
  if (map.getLayer('desert-fill')) map.setPaintProperty('desert-fill', 'fill-opacity', d ? .4 : .42);
}
/* animated dash flow */
const SEQ = [[0, 4, 3], [.5, 4, 2.5], [1, 4, 2], [1.5, 4, 1.5], [2, 4, 1], [2.5, 4, .5], [3, 4, 0], [0, .5, 3, 3.5], [0, 1, 3, 3], [0, 1.5, 3, 2.5], [0, 2, 3, 2], [0, 2.5, 3, 1.5], [0, 3, 3, 1], [0, 3.5, 3, .5]];
function startFlow() {
  if (REDUCED) return; let last = 0, i = 0;
  (function f(t) { requestAnimationFrame(f); if (!S.res || t - last < 70) return; last = t; map.setPaintProperty('r-flow', 'line-dasharray', SEQ[(i++) % SEQ.length]); })(0);
}

/* ---------- optional data ---------- */
async function tryJson(u) { try { const r = await fetch(u); if (!r.ok) return null; return await r.json(); } catch (e) { return null; } }
async function tryOptional() {
  const [desert, kpis, gaps] = await Promise.all([tryJson('data/desert.geojson'), tryJson('data/kpis.json'), tryJson('data/gaps.geojson')]);
  if (desert && desert.features) {
    map.addSource('desert', { type: 'geojson', data: desert });
    map.addLayer({ id: 'desert-fill', type: 'fill', source: 'desert', layout: { visibility: 'none' }, paint: { 'fill-opacity': .42, 'fill-color': ['interpolate', ['linear'], ['coalesce', ['get', 'desert_score'], 0], 0, '#fde9a8', 35, '#f9a65a', 70, '#e0533d', 100, '#b01e3c'] } }, 'l-bus');
    S.hasDesert = true; setToggleAvail('desert', true);
    $('#distCard .pending')?.remove();
  }
  if (gaps && gaps.features && gaps.features.length) {
    map.addSource('gaps', { type: 'geojson', data: gaps });
    map.addLayer({ id: 'gaps-line', type: 'line', source: 'gaps', layout: { visibility: 'none', 'line-cap': 'round' }, paint: { 'line-color': '#e11d74', 'line-width': 3.5, 'line-dasharray': [2, 1.6] } });
    S.hasGaps = true; setToggleAvail('gaps', true);
  }
  if (kpis) { S.kpis = kpis; buildKpis(); buildDistricts(); }
}

/* ---------- toggles / legend ---------- */
const TOGGLES = [
  { id: 'micro', label: 'Microbus', sub: 'Orange, 8-seat, coop minibus', color: '#F28C28', layers: ['l-micro'], on: true },
  { id: 'bus', label: 'Minibus / Bus', sub: 'CTA bus, CTA minibus, Mwasalat Misr', color: '#1E7DC8', layers: ['l-bus'], on: true },
  { id: 'metro', label: 'Metro', sub: 'Lines 1, 2 and 3', color: '#00AF23', layers: ['l-metro-case', 'l-metro', 'l-metro-st'], on: true },
  { id: 'stops', label: 'Stops', sub: 'Appear from zoom 13', color: '#8a8478', layers: ['l-stops'], on: true },
  { id: 'desert', label: 'Transit-desert heatmap', sub: 'Waiting for desert.geojson', color: '#e0533d', layers: ['desert-fill'], on: false, avail: false },
  { id: 'gaps', label: 'Proposed new routes', sub: 'Waiting for gaps.geojson', color: '#e11d74', layers: ['gaps-line'], on: false, avail: false },
  { id: 'access', label: 'Wheelchair-accessible stops', sub: 'No accessibility data in this feed', color: '#2563eb', layers: [], on: false, avail: false }
];
function buildToggles() {
  $('#toggles').innerHTML = TOGGLES.map(t => `<div class="tg" id="tg-${t.id}" ${t.avail === false ? 'aria-disabled="true"' : ''}><span class="sw" style="background:${t.color}"></span><div class="lab"><b id="lb-${t.id}">${t.label}</b><small>${t.sub}</small></div><span class="switch-hit"><button class="switch" role="switch" id="sw-${t.id}" aria-labelledby="lb-${t.id}" aria-checked="${t.on}" ${t.avail === false ? 'disabled' : ''}></button></span></div>`).join('');
  $$('.switch').forEach(b => b.addEventListener('click', () => { const t = TOGGLES.find(x => 'sw-' + x.id === b.id); t.on = !t.on; b.setAttribute('aria-checked', t.on); applyToggle(t); }));
}
function applyToggle(t) {
  t.layers.forEach(l => map.getLayer(l) && map.setLayoutProperty(l, 'visibility', t.on ? 'visible' : 'none'));
  if (t.id === 'desert') $('#desertLegend').hidden = !(t.on && S.hasDesert);
}
function setToggleAvail(id, ok) {
  const t = TOGGLES.find(x => x.id === id); t.avail = ok; const row = $('#tg-' + id); if (!row) return;
  row.removeAttribute('aria-disabled'); $('#sw-' + id).disabled = !ok; row.querySelector('small').textContent = id === 'desert' ? 'Population far from any mapped stop (straight-line distance)' : 'Straight lines from unserved clusters to the nearest hub: a heuristic, not designed routes';
}
function buildLegend() {
  const items = [['#F28C28', 'Orange microbus (14-seat)'], ['#E5B800', '8-seat microbus'], ['#8E5BD0', 'Coop minibus (29-seat)'], ['#1E7DC8', 'CTA bus'], ['#1AA99A', 'CTA minibus'], ['#D1456B', 'Mwasalat Misr bus']];
  $('#legend').innerHTML = items.map(([c, l]) => `<div class="lg-row"><i style="height:5px;background:${c}"></i>${l}</div>`).join('') +
    `<div class="lg-row"><i style="height:7px;background:#00AF23;box-shadow:0 0 0 2px #14110c"></i>Metro (cased)</div>
     <div class="lg-sub">Line width shows peak frequency (vehicles per hour)</div>
     <div class="lg-w"><div><i style="height:1.5px"></i>1</div><div><i style="height:3px"></i>6</div><div><i style="height:5px"></i>15</div><div><i style="height:8px"></i>30+</div></div>`;
}

/* ---------- KPIs ---------- */
function computeKpis() {
  const P = S.data.patterns, routes = new Map();
  P.forEach(p => { const km = p.cum_km[p.cum_km.length - 1] || 0; routes.set(p.route, Math.max(routes.get(p.route) || 0, km)); });
  const km = [...routes.values()].reduce((a, b) => a + b, 0);
  return [
    { label: 'Routes', value: routes.size, sub: P.length + ' directional patterns' },
    { label: 'Stops', value: S.data.stops.length, sub: 'mapped boarding points' },
    { label: 'Route km', value: Math.round(km), sub: 'one-way length, all routes' },
    { label: 'Metro stations', value: S.metroStations ?? new Set(P.filter(p => p.mode === 'metro').flatMap(p => p.stops.map(i => S.data.stops[i].n))).size, sub: '3 lines, Cairo Metro' }
  ];
}
function buildKpis() {
  const list = S.kpis && S.kpis.headline && S.kpis.headline.length ? S.kpis.headline : computeKpis();
  $('#kpis').innerHTML = list.map((k, i) => `<div class="kpi" style="animation-delay:${i * 70}ms"><div class="v" data-v="${esc(k.value)}">${esc(k.value)}</div><div class="l">${esc(k.label)}</div><div class="s">${esc(k.sub || '')}</div></div>`).join('');
  S.kpiAnim = true;
}
function animateCounts() {
  $$('#kpis .v').forEach(el => { const raw = el.dataset.v, m = /^([^\d-]*)(-?[\d,.]+)(.*)$/.exec(raw); if (!m) return; const n = parseFloat(m[2].replace(/,/g, '')), dec = (m[2].split('.')[1] || '').length; countUp(el, n, v => m[1] + (dec ? v.toFixed(dec) : Math.round(v).toLocaleString('en-US')) + m[3], 900); });
}
function buildOperatorBars() {
  const by = {}; const seen = new Set();
  S.data.patterns.forEach(p => { const a = p.agency; const o = by[a] = by[a] || { routes: new Set(), km: 0, color: '#' + p.color.replace('#', '') }; if (!o.routes.has(p.route)) { o.routes.add(p.route); } o.km += 0; });
  const rk = new Map(); S.data.patterns.forEach(p => { const k = p.route; rk.set(k, Math.max(rk.get(k) || 0, p.cum_km[p.cum_km.length - 1] || 0)); });
  Object.values(by).forEach(o => o.km = 0);
  S.data.patterns.forEach(p => { if (!seen.has(p.route)) { seen.add(p.route); by[p.agency].km += rk.get(p.route); } });
  const rows = Object.entries(by).sort((a, b) => b[1].km - a[1].km), max = rows[0][1].km;
  $('#opBars').innerHTML = '<div class="bars">' + rows.map(([a, o]) => `<div class="bar"><div class="bt"><span>${AG[a]?.label || S.data.agencies[a] || a}</span><span>${o.routes.size} routes &middot; ${Math.round(o.km)} km</span></div><div class="tr"><i data-w="${(o.km / max * 100).toFixed(1)}" style="background:${o.color}"></i></div></div>`).join('') + '</div>';
  buildDistricts();
}
function buildDistricts() {
  const el = $('#districts'), d = S.kpis && S.kpis.districts;
  if (!d || !d.length) { el.innerHTML = '<p class="pending">District coverage and transit-desert scores will appear here once the population analysis is added.</p>'; return; }
  const r = d.slice().sort((a, b) => (b.desert_score ?? 0) - (a.desert_score ?? 0));
  const fmt = n => n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : n;
  el.innerHTML = `<table class="dist"><thead><tr><th>District</th><th>Pop.</th><th class="sp" title="Straight-line distance to the nearest mapped stop">Within 400 / 800 m (straight line)</th><th>Desert</th></tr></thead><tbody>${r.map(x => `<tr><td>${esc(x.name)}</td><td>${fmt(x.pop || 0)}</td><td class="sp"><div class="sparks"><i style="width:${x.pct_400m || 0}%;background:var(--accent)"></i><i style="width:${x.pct_800m || 0}%;background:var(--muted);opacity:.55"></i></div></td><td><b>${Math.round(x.desert_score ?? 0)}</b></td></tr>`).join('')}</tbody></table>`;
}
function animateBars() { requestAnimationFrame(() => { $$('.bar i[data-w]').forEach(i => i.style.width = i.dataset.w + '%'); animateCounts(); }); }

/* ---------- stop index + search ---------- */
function buildStopIndex() {
  const g = new Map(), metro = new Set(); S.data.patterns.forEach(p => p.mode === 'metro' && p.stops.forEach(i => metro.add(i)));
  S.data.stops.forEach((s, i) => { let e = g.get(s.n); if (!e) g.set(s.n, e = { n: s.n, la: 0, lo: 0, c: 0, metro: false, key: norm(s.n) }); e.la += s.lat; e.lo += s.lon; e.c++; if (metro.has(i)) e.metro = true; });
  S.names = [...g.values()].map(e => ({ n: e.n, lat: e.la / e.c, lon: e.lo / e.c, c: e.c, metro: e.metro, key: e.key }));
}
function norm(s) { return s.toLowerCase().normalize('NFKD').replace(/[ً-ٰٟ]/g, '').replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/[^\p{L}\p{N} ]/gu, ' ').replace(/\s+/g, ' ').trim(); }
function search(q) {
  q = norm(q); if (!q) return []; const out = [];
  for (const e of S.names) { const i = e.key.indexOf(q); if (i < 0) continue; out.push([(i === 0 ? 0 : e.key[i - 1] === ' ' ? 1 : 2) + (e.metro ? -.5 : 0) + e.key.length / 400, e]); }
  return out.sort((a, b) => a[0] - b[0]).slice(0, 7).map(x => x[1]);
}
['A', 'B'].forEach(k => {
  const inp = $('#in' + k), ul = $('#sug' + k); let items = [], sel = -1;
  const close = () => { ul.hidden = true; inp.setAttribute('aria-expanded', 'false'); sel = -1; };
  const render = () => { ul.innerHTML = items.map((e, i) => `<li role="option" id="o${k}${i}" data-i="${i}" aria-selected="${i === sel}"><span class="${isAr(e.n) ? 'ar' : ''}">${esc(e.n)}</span><small>${e.metro ? 'Metro station' : e.c + ' stop' + (e.c > 1 ? 's' : '')}</small></li>`).join(''); ul.hidden = !items.length; inp.setAttribute('aria-expanded', !!items.length); };
  const pick = e => { close(); setPoint(k, [e.lat, e.lon], e.n, true); inp.blur(); };
  inp.addEventListener('input', () => { items = search(inp.value); sel = -1; render(); $(`[data-clear=${k}]`).hidden = !inp.value; });
  inp.addEventListener('focus', () => { if (MOBILE()) setSheet('full'); inp.select(); });
  inp.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % Math.max(items.length, 1); render(); inp.setAttribute('aria-activedescendant', `o${k}${sel}`); }
    else if (e.key === 'Enter' && items.length) { e.preventDefault(); pick(items[Math.max(sel, 0)]); }
    else if (e.key === 'Escape') close();
  });
  ul.addEventListener('mousedown', e => { const li = e.target.closest('li'); if (li) { e.preventDefault(); pick(items[+li.dataset.i]); } });
  ul.addEventListener('touchend', e => { const li = e.target.closest('li'); if (li) { e.preventDefault(); pick(items[+li.dataset.i]); } });
  inp.addEventListener('blur', () => setTimeout(close, 120));
});
$$('[data-clear]').forEach(b => b.addEventListener('click', () => { clearPoint(b.dataset.clear); $('#in' + b.dataset.clear).focus(); }));
$('#swap').addEventListener('click', () => { const a = S.A, b = S.B; S.A = S.B = null; setPoint('A', b && b.ll, b && b.name, false, true); setPoint('B', a && a.ll, a && a.name, false, true); plan(); });

/* ---------- points + markers ---------- */
function pinEl(k) {
  const c = k === 'A' ? css('--A') : css('--B'), el = document.createElement('div');
  el.innerHTML = `<svg class="pin" viewBox="0 0 34 44" aria-label="${k === 'A' ? 'Origin' : 'Destination'} marker"><path d="M17 43C17 43 3 28 3 16a14 14 0 0128 0C31 28 17 43 17 43z" fill="${c}" stroke="#fff" stroke-width="2.5"/><text x="17" y="22" text-anchor="middle" font-family="Space Grotesk,sans-serif" font-weight="700" font-size="15" fill="#fff">${k}</text></svg>`;
  return el.firstChild;
}
function nearestName(ll) {
  if (!S.net) return null; let best = null;
  for (const [j, w] of S.net.access(ll[0], ll[1], 900)) if (!best || w < best[1]) best = [j, w];
  return best ? { name: S.data.stops[best[0]].n, m: Math.round(best[1] * 1.25 / 1.3) } : null;
}
function setPoint(k, ll, name, fly, silent) {
  if (!ll) { clearPoint(k, true); return; }
  if (!name) { const nn = nearestName(ll); name = nn ? (nn.m < 60 ? nn.name : `Near ${nn.name}`) : ll[0].toFixed(4) + ', ' + ll[1].toFixed(4); }
  S[k] = { ll, name };
  const inp = $('#in' + k); inp.value = name; $(`[data-clear=${k}]`).hidden = false;
  if (mk[k]) mk[k].setLngLat([ll[1], ll[0]]);
  else {
    mk[k] = new maplibregl.Marker({ element: pinEl(k), anchor: 'bottom', draggable: true }).setLngLat([ll[1], ll[0]]).addTo(map);
    mk[k].on('dragend', () => { const p = mk[k].getLngLat(); setPoint(k, [p.lat, p.lng]); });
  }
  if (silent) return;
  if (fly && !(S.A && S.B)) map.flyTo({ center: [ll[1], ll[0]], zoom: Math.max(map.getZoom(), 13), duration: REDUCED ? 0 : 1200, offset: MOBILE() ? [0, -80] : [200, 0] });
  plan();
}
function clearPoint(k, silent) {
  S[k] = null; $('#in' + k).value = ''; $(`[data-clear=${k}]`).hidden = true;
  if (mk[k]) { mk[k].remove(); delete mk[k]; }
  if (!silent) plan();
}
function runDemo(i) {
  const d = DEMOS[i]; clearPoint('A', true); clearPoint('B', true);
  setPoint('A', d.a, d.an, false, true); setPoint('B', d.b, d.bn, false, true); plan();
}
$$('[data-demo]').forEach(b => b.addEventListener('click', () => runDemo(+b.dataset.demo)));

/* ---------- mode / click ---------- */
function setInspect(on) {
  S.inspect = on; $('#mode-plan').classList.toggle('on', !on); $('#mode-inspect').classList.toggle('on', on);
  $('#mode-plan').setAttribute('aria-pressed', !on); $('#mode-inspect').setAttribute('aria-pressed', on);
  map.getCanvas().style.cursor = on ? 'help' : 'crosshair'; if (!on) { S.pinned = null; hideCard(); }
}
$('#mode-plan').onclick = () => setInspect(false); $('#mode-inspect').onclick = () => setInspect(true);
function hitLine(pt) {
  const r = MOBILE() ? 10 : 6, fs = map.queryRenderedFeatures([[pt.x - r, pt.y - r], [pt.x + r, pt.y + r]], { layers: ['l-micro', 'l-bus', 'l-metro'].filter(l => map.getLayer(l) && map.getLayoutProperty(l, 'visibility') !== 'none') });
  if (!fs.length) return null; return fs.sort((a, b) => (a.layer.id === 'l-metro' ? -1e3 : 0) - (b.layer.id === 'l-metro' ? -1e3 : 0) || b.properties.tph_peak - a.properties.tph_peak)[0];
}
function onMapClick(e) {
  if (!ready || S.tab === 'evidence') return;
  if (S.inspect) { const f = hitLine(e.point); if (f) { S.pinned = f.properties.id; showCard(f.properties, true); setHl(f.properties.id); } else { S.pinned = null; hideCard(); } return; }
  const ll = [e.lngLat.lat, e.lngLat.lng];
  if (!S.A) setPoint('A', ll); else if (!S.B) setPoint('B', ll); else setPoint('B', ll);
  if (MOBILE() && S.sheet === 'full') setSheet('half');
}
/* A tap also fires compatibility mouse events; a hover card opened by them would cover the tap point and swallow the click. */
let lastTouch = 0; document.addEventListener('touchstart', () => { lastTouch = Date.now(); }, { capture: true, passive: true });
function onMapHover(e) {
  if (!ready || S.tab === 'evidence' || e.originalEvent.pointerType === 'touch' || Date.now() - lastTouch < 1200) return;
  if (S.pinned) return;
  const f = hitLine(e.point);
  map.getCanvas().style.cursor = f ? 'pointer' : (S.inspect ? 'help' : 'crosshair');
  if (f) { setHl(f.properties.id); showCard(f.properties, false); }
  else {
    setHl(''); hideCard();
    if (S.hasDesert && TOGGLES.find(t => t.id === 'desert').on) {
      const d = map.queryRenderedFeatures(e.point, { layers: ['desert-fill'] })[0];
      if (d) { const p = d.properties; popup(e.lngLat, `<b>${esc(p.district || 'Cell')}</b><br>Desert score ${Math.round(p.desert_score)} &middot; pop ${Math.round(p.pop || 0).toLocaleString('en-US')} &middot; ${p.stops_400m ?? 0} stops in 400 m`); return; }
    }
    popup(null);
  }
}
let pop; function popup(ll, html) { if (!ll) { pop && pop.remove(); pop = null; return; } if (!pop) pop = new maplibregl.Popup({ closeButton: false, offset: 12 }); pop.setLngLat(ll).setHTML(html).addTo(map); }
function setHl(id) { if (!map.getLayer('hl')) return; const f = ['==', ['get', 'id'], id || '']; map.setFilter('hl', f); map.setFilter('hl-case', f); }
function showCard(p, pinned) {
  const c = $('#linecard'), col = p.color.startsWith('#') ? p.color : '#' + p.color;
  c.className = 'linecard' + (pinned ? '' : ' hover'); c.hidden = false;
  const f = v => v == null ? '-' : v;
  c.innerHTML = `<button class="x" aria-label="Close route card">&times;</button><div class="lh"><span class="lchip" style="--c:${col};--ink:${ink(col)}">${esc(p.short)}</span><span class="eyebrow">${AG[p.agency]?.label || ''}</span></div><h3>${esc(p.name)}</h3><div class="ag">${esc(p.agency_name)}</div><div class="stats"><div><b>${p.km} km</b><span>length</span></div><div><b>${p.stops}</b><span>stops</span></div><div><b>${f(p.ride_min_peak)} min</b><span>ride, peak</span></div><div><b>${f(p.headway_peak_min)} min</b><span>headway, peak</span></div><div><b>${f(p.headway_mid_min)} min</b><span>headway, midday</span></div><div><b>${f(p.tph_peak)}</b><span>vehicles / h</span></div></div>`;
  c.querySelector('.x').onclick = () => { S.pinned = null; hideCard(); setHl(''); };
}
function hideCard() { $('#linecard').hidden = true; }
$('#linecard').addEventListener('mouseleave', () => {});

/* ---------- planning ---------- */
let planTimer;
function plan() { clearTimeout(planTimer); planTimer = setTimeout(doPlan, 60); }
function doPlan() {
  if (!S.net) return;
  if (!(S.A && S.B)) { S.res = null; clearRoute(); $('#results').hidden = true; $('#empty').hidden = false; paintTheme(); return; }
  const t0 = performance.now();
  const r = S.net.plan(S.A.ll, S.B.ll, S.t);
  S.res = r; S.ms = Math.round(performance.now() - t0);
  $('#empty').hidden = true; $('#results').hidden = false;
  renderResults(true); paintTheme();
}
const MODES = [['fastest', 'Fastest'], ['fewest', 'Fewest transfers'], ['cheapest', 'Cheapest']];
function renderResults(fit) {
  const r = S.res, M = $('#modes'), J = $('#journey');
  if (!r || r.error) {
    M.hidden = true; clearRoute();
    const night = S.t >= 82800 || S.t < 21600;
    let why = r?.error || 'Try other points.';
    if (/No stop within/.test(why) && S.A && S.B) { const na = !S.net.access(S.A.ll[0], S.A.ll[1]).length, nb = !S.net.access(S.B.ll[0], S.B.ll[1]).length; why = `No mapped stop within an 800 m walk (about 615 m in a straight line) of ${na && nb ? 'the origin or the destination' : na ? 'the origin (A)' : 'the destination (B)'}`; }
    J.innerHTML = `<div class="err"><b>No journey found</b>${esc(why.replace(/\.$/, ''))}. ${night ? 'Few services run at this hour; try a daytime departure.' : 'Move the pin closer to a served road, or change the time.'}</div>`;
    S.res = r ? { ...r } : null; if (S.res) S.res.fastest = null;
    if (MOBILE() && S.sheet === 'peek') setSheet('half');   /* otherwise the message stays below the fold */
    return;
  }
  M.hidden = false;
  const data = {}; for (const [k] of MODES) data[k] = buildItin(r[k]);
  M.innerHTML = MODES.map(([k, l]) => { const d = data[k]; return `<button class="mode" role="radio" data-m="${k}" aria-checked="${S.mode === k}"><div class="ml">${l}</div><div class="mt"><span data-n="${mins(d.total)}">${mins(d.total)}</span><small>min</small></div><div class="ms"><b>${egp(d.fare)} EGP</b></div><div class="ms">${d.k} ride${d.k === 1 ? '' : 's'}</div></button>`; }).join('');
  $$('.mode', M).forEach((b, i) => { countUp($('[data-n]', b), +$('[data-n]', b).dataset.n, v => Math.round(v), 600); b.onclick = () => { S.mode = b.dataset.m; renderResults(true); }; });
  S.itin = data;
  const d = data[S.mode];
  J.innerHTML = `<div class="summary"><div><div class="big">${hhmm(S.t)} &rarr; ${hhmm(S.t + d.total)}</div><div class="sub">${d.k} boarding${d.k === 1 ? '' : 's'} &middot; ${Math.round(d.walk / 60)} min walking &middot; ${d.wait ? 'about ' + Math.round(d.wait / 60) + ' min waiting' : 'no waiting'}</div></div><div class="fare" title="Estimate: see the note below">${d.farePart ? 'about ' : ''}${egp(d.fare)} EGP</div></div><ol class="itin">${d.steps.map((s, i) => stepHtml(s, i)).join('')}</ol><p class="note fare-note"><strong>What is real here.</strong> Routes, stops and one headway per route come from the 2018-19 Transport for Cairo survey; waits are half that headway (30 min at most), not observed. Fares: CTA bus (13 EGP), CTA-licensed minibus (19 EGP) and metro tickets are the official 2026 fares; <strong>microbus fares are estimated</strong> from the distance ridden (no per-km tariff is published). Walks to and from stops are at most 800 m, measured as straight line &times; 1.3.</p>`;
  $$('.step', J).forEach((el, i) => el.addEventListener('click', () => { const s = d.steps[i]; if (s.bounds) fitTo(s.bounds); if (MOBILE()) setSheet('half'); }));
  drawRoute(d, fit);
  if (MOBILE() && fit && S.sheet === 'peek') setSheet('half');
}
function stepHtml(s, i) {
  const delay = `style="animation-delay:${120 + i * 110}ms;--c:${s.color || ''};--ink:${s.color ? ink(s.color) : ''}"`;
  if (s.type === 'walk') return `<li class="step walk" ${delay}><div class="node">${ICON.walk}</div><div class="sbody"><div class="t">Walk ${mins(s.sec)} min</div><div class="m">${s.last ? 'to your destination' : 'to ' + nameHtml(s.toName)} &middot; ${Math.round(s.sec * 1.25 / 10) * 10} m</div></div></li>`;
  const ic = s.metro ? ICON.metro : ICON.bus;
  return `<li class="step ride" ${delay}><div class="node">${ic}</div><div class="sbody"><div class="row1"><span class="lchip">${esc(s.short)}</span><span class="t">${esc(s.label)}</span></div><div class="m">${s.n} stop${s.n === 1 ? '' : 's'} &middot; ${mins(s.ride)} min ride &middot; wait about ${mins(s.wait)} min &middot; ${s.sameTicket ? 'same metro ticket' : (s.est ? 'est. ' : '') + egp(s.fare) + ' EGP'}</div><div class="m">${nameHtml(s.fromName)} &rarr; ${nameHtml(s.toName)}</div></div></li>`;
}
const nameHtml = n => `<span class="${isAr(n) ? 'ar' : ''}">${esc(n)}</span>`;

function buildItin(j) {
  const net = S.net, P = S.data.patterns, ST = S.data.stops, steps = []; let t = S.t, walk = 0, wait = 0;
  j.legs.forEach(l => {
    if (l.type === 'walk') { const o = { type: 'walk', sec: l.sec, toName: ST[l.to].n, from: l.from, to: l.to }; steps.push(o); t += l.sec; walk += l.sec; }
    else {
      const p = P[l.pattern], w = net.window(p, t) || p.wins[0], wt = Math.min(w.h / 2, 1800), ride = Math.max(60, w.arr[l.apos] - w.dep[l.bpos]);
      const ag = AG[p.agency]; steps.push({ type: 'ride', pattern: l.pattern, short: p.short, label: (ag?.label || p.agency) + (p.mode === 'metro' ? '' : ''), metro: p.mode === 'metro', color: p.color.startsWith('#') ? p.color : '#' + p.color, n: l.apos - l.bpos, ride, wait: wt, fare: l.fare, sameTicket: !!l.sameTicket, est: p.mode !== 'metro' && p.agency !== 'CTA' && p.agency !== 'CTA_M', fromName: ST[l.from].n, toName: ST[l.to].n, bpos: l.bpos, apos: l.apos });
      t += wt + ride; wait += wt;
    }
  });
  const da = net.access(S.B.ll[0], S.B.ll[1]).find(x => x[0] === j.destStop), fsec = da ? da[1] : hav([ST[j.destStop].lat, ST[j.destStop].lon], S.B.ll) * 1.3 / 1.25;
  steps.push({ type: 'walk', sec: fsec, last: true, from: j.destStop, toName: 'Destination' }); walk += fsec;
  const total = j.arrive - S.t, k = j.legs.filter(l => l.type === 'ride').length;
  return { steps, total: Math.max(total, 60), fare: j.fare, farePart: steps.some(s => s.est), k, walk, wait, destStop: j.destStop };
}

/* ---------- route drawing ---------- */
function rideCoords(s) {
  const p = S.data.patterns[s.pattern], g = S.data.geom[p.id], A = S.data.stops[p.stops[s.bpos]], B = S.data.stops[p.stops[s.apos]];
  const near = (st, from, to) => { let bi = -1, bd = 1e18; for (let i = from; i < to; i++) { const d = (g[i][0] - st.lon) ** 2 + (g[i][1] - st.lat) ** 2; if (d < bd) { bd = d; bi = i; } } return bi; };
  if (g && g.length > 1) { const i = near(A, 0, g.length), j = near(B, i, g.length); if (j > i) return [[A.lon, A.lat], ...g.slice(i, j + 1), [B.lon, B.lat]]; }
  return p.stops.slice(s.bpos, s.apos + 1).map(i => [S.data.stops[i].lon, S.data.stops[i].lat]);
}
function drawRoute(d, fit) {
  const F = [], ST = S.data.stops, all = []; let prev = [S.A.ll[1], S.A.ll[0]];
  d.steps.forEach((s, i) => {
    let c;
    if (s.type === 'ride') { c = rideCoords(s); F.push({ type: 'Feature', properties: { k: 'ride', color: s.color }, geometry: { type: 'LineString', coordinates: c } }); F.push({ type: 'Feature', properties: { k: 'pt' }, geometry: { type: 'Point', coordinates: c[0] } }, { type: 'Feature', properties: { k: 'pt' }, geometry: { type: 'Point', coordinates: c[c.length - 1] } }); prev = c[c.length - 1]; }
    else { const to = s.last ? [S.B.ll[1], S.B.ll[0]] : [ST[s.to].lon, ST[s.to].lat]; const from = s.last ? [ST[s.from].lon, ST[s.from].lat] : (s.from != null ? [ST[s.from].lon, ST[s.from].lat] : prev); c = [from, to]; F.push({ type: 'Feature', properties: { k: 'walk' }, geometry: { type: 'LineString', coordinates: c } }); prev = to; }
    s.bounds = c; all.push(...c);
  });
  map.getSource('route').setData({ type: 'FeatureCollection', features: F });
  routeOpacity();
  S.routeFeats = F; document.dispatchEvent(new CustomEvent('cmm:route', { detail: { feats: F, fit } }));
  if (fit && !S.d3) fitTo(all);
}
/* in 3D the ride legs are drawn as an arch by view3d.js; the flat line stays as a faint ground trace */
function routeOpacity() { const o = S.d3 ? { 'r-case': 0, 'r-line': .3, 'r-flow': 0, 'r-walk': 1, 'r-walk-b': .9 } : { 'r-case': .95, 'r-line': 1, 'r-flow': .95, 'r-walk': 1, 'r-walk-b': .9 }; for (const l in o) map.setPaintProperty(l, 'line-opacity', o[l]); }
function clearRoute() {
  if (!map.getSource('route')) return; map.getSource('route').setData({ type: 'FeatureCollection', features: [] });
  if (S.routeFeats) { S.routeFeats = null; document.dispatchEvent(new CustomEvent('cmm:route', { detail: { feats: null } })); }
  ['r-case', 'r-line', 'r-flow', 'r-walk', 'r-walk-b'].forEach(l => map.setPaintProperty(l, 'line-opacity', 0));
}
function fitTo(coords) {
  const b = new maplibregl.LngLatBounds(); coords.forEach(c => b.extend(c)); if (S.A) b.extend([S.A.ll[1], S.A.ll[0]]); if (S.B) b.extend([S.B.ll[1], S.B.ll[0]]);
  if (b.isEmpty()) return;
  const pad = MOBILE() ? { top: 90, bottom: innerHeight * .52 + 24, left: 36, right: 36 } : { left: 440, top: 80, right: 50, bottom: 60 };
  map.fitBounds(b, { padding: pad, duration: REDUCED ? 0 : 1400, maxZoom: 15.5, bearing: map.getBearing(), essential: true });
}

/* ---------- time ---------- */
function setTime(t, fromPreset) {
  S.t = t; $('#timeOut').textContent = hhmm(t); $('#timeRange').value = t;
  $$('#presets button').forEach(b => b.setAttribute('aria-checked', +b.dataset.t === t));
  document.dispatchEvent(new CustomEvent('cmm:time', { detail: t }));
  plan();
}
$$('#presets button').forEach(b => b.addEventListener('click', () => setTime(+b.dataset.t)));
$('#timeRange').addEventListener('input', e => setTime(+e.target.value));
$('#presets').addEventListener('keydown', e => { const bs = $$('#presets button'), i = bs.indexOf(document.activeElement), d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (d && i > -1) { e.preventDefault(); bs[(i + d + 4) % 4].focus(); bs[(i + d + 4) % 4].click(); } });

window.__cmm = { S, runDemo, setTime, setSheet, setInspect, selectTab, get map() { return map; } };
})();
