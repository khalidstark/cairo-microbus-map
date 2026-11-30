/* Cairo Microbus Map - Evidence tab. Hand-written SVG charts + map layers. Needs window.CMM (set by app.js). */
(function () {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const num = (v, d = 0) => Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (v, d = 0) => (v * 100).toFixed(d) + '%';
const MINUS = '−';
const sgn = (v, d = 0) => { const s = Math.abs(v).toFixed(d); return Number(s) === 0 ? '\u00b10' : (v < 0 ? MINUS : '+') + s; };
const isNum = v => typeof v === 'number' && isFinite(v);
const short = n => n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'k' : String(Math.round(n));

let C = null, map = null;
let token = 0, cur = null;
const VIEWS = [
  { id: 'gap', label: 'Car gap', sub: 'transit vs car', title: 'Transit vs car gap' },
  { id: 'tod', label: 'Time of day', sub: 'traffic by hour', title: 'Time of day' },
  { id: 'fail', label: 'If it fails', sub: 'disruption', title: 'If it fails' },
  { id: 'scan', label: 'Deserts?', sub: 'spatial scan', title: 'Are transit deserts real?' },
  { id: 'units', label: 'Pop. units', sub: 'WorldPop vs units', title: 'Population units' },
  { id: 'heat', label: 'Heat', sub: 'walks and shade', title: 'Heat exposure' }
];
const ST = {
  gap: { metric: 'gap', od: true },
  fail: { scn: 'm1', prof: 'step_free' },
  scan: { method: 'sampled20' },
  tod: {}, units: {}, heat: { layer: 'lst', xvar: 'cov' }
};

/* ---------- data ---------- */
const cache = {};
async function load(name) {
  if (cache[name]) return cache[name];
  try { const r = await fetch('data/' + name, { cache: 'no-cache' }); if (!r.ok) throw new Error(r.status); const tx = await r.text(); const j = JSON.parse(tx.replace(/(:\s*|[\[,]\s*)-?(NaN|Infinity)(?=\s*[,\]}])/g, '$1null')); return (cache[name] = j); }
  catch (e) { return null; }
}

/* ---------- map ownership (so switching views cleans up) ---------- */
const own = { layers: [], sources: [], markers: [], handlers: [], images: [], popup: null };
const ramp = () => [0, 1, 2, 3, 4].map(i => C.css('--ev-r' + i));
function rampExpr(val, lo, hi) {
  const c = ramp(), e = ['interpolate', ['linear'], val];
  c.forEach((col, i) => e.push(lo + (hi - lo) * i / 4, col));
  return e;
}
const rampAt = (t) => { const c = ramp(); return c[Math.max(0, Math.min(4, Math.round(t * 4)))]; };
function addSrc(id, data) { if (map.getSource(id)) map.getSource(id).setData(data); else map.addSource(id, { type: 'geojson', data }); if (!own.sources.includes(id)) own.sources.push(id); }
function addLyr(layer, before) {
  if (map.getLayer(layer.id)) map.removeLayer(layer.id);
  map.addLayer(layer, before && map.getLayer(before) ? before : undefined);
  own.layers.push(layer.id);
}
const underLines = () => (map.getLayer('l-bus') ? 'l-bus' : undefined);
function onMap(evt, layer, fn) { layer ? map.on(evt, layer, fn) : map.on(evt, fn); own.handlers.push([evt, layer, fn]); }
function popup(ll, html) {
  if (!ll) { if (own.popup) { own.popup.remove(); own.popup = null; } return; }
  if (!own.popup) own.popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10, maxWidth: '250px' });
  own.popup.setLngLat(ll).setHTML(html).addTo(map);
}
function clearMap() {
  popup(null);
  own.handlers.forEach(([e, l, f]) => { try { l ? map.off(e, l, f) : map.off(e, f); } catch (x) {} });
  own.layers.forEach(l => { if (map.getLayer(l)) map.removeLayer(l); });
  own.sources.forEach(s => { if (map.getSource(s)) map.removeSource(s); });
  own.images.forEach(i => { if (map.hasImage(i)) map.removeImage(i); });
  own.markers.forEach(m => m.remove());
  own.layers = []; own.sources = []; own.markers = []; own.handlers = []; own.images = [];
  if (map) map.getCanvas().style.cursor = '';
  heatLayer();
}
function marker(el, lngLat) { const m = new maplibregl.Marker({ element: el, anchor: 'center' }).setLngLat(lngLat).addTo(map); own.markers.push(m); return m; }
function bboxOf(feats) {
  let b = null;
  const walk = c => { if (typeof c[0] === 'number') { if (!b) b = [c[0], c[1], c[0], c[1]]; else { b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]); b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]); } } else c.forEach(walk); };
  feats.forEach(f => walk(f.geometry.coordinates));
  return b;
}
const pad = () => C.MOBILE() ? { top: 84, bottom: Math.round(innerHeight * .52) + 16, left: 28, right: 28 } : { left: 450, top: 70, right: 60, bottom: 50 };
function fit(b, maxZoom = 12.5) { if (!b) return; map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: pad(), duration: C.REDUCED ? 0 : 900, maxZoom, essential: true }); }
function circlePoly(lon, lat, r, n = 72) {
  const pts = [], dLat = r / 111320, dLon = r / (111320 * Math.cos(lat * Math.PI / 180));
  for (let i = 0; i <= n; i++) { const a = i / n * 2 * Math.PI; pts.push([lon + dLon * Math.cos(a), lat + dLat * Math.sin(a)]); }
  return { type: 'Polygon', coordinates: [pts] };
}
const outlineCol = () => C.theme() === 'dark' ? '#0c1016' : '#ffffff';

/* ---------- shared UI ---------- */
const body = () => $('#evBody');
const live = t => { const e = $('#evLive'); if (e) e.textContent = t; };
const ICON_WAIT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>';
function pending(title, file, what) {
  return `<div class="ev-view"><h2 class="ev-h">${esc(title)}</h2><div class="card ev-pending">${ICON_WAIT}<b>Not available yet</b><p>${what}</p><p style="margin-top:8px">Expected file: <code>data/${esc(file)}</code></p></div></div>`;
}
function unavailable(title, files) {
  return `<div class="ev-view"><h2 class="ev-h">${esc(title)}</h2><div class="card ev-pending">${ICON_WAIT}<b>Not available yet</b><p>This analysis could not be loaded (${files.map(esc).join(', ')}). The rest of the map keeps working. Try again in a moment.</p></div></div>`;
}
const kpi = (v, l, s, ci, cls = '') => `<div class="kpi ${cls}"><div class="v">${v}</div><div class="l">${l}</div>${s ? `<div class="s">${s}</div>` : ''}${ci ? `<div class="ci">${ci}</div>` : ''}</div>`;
const ciTxt = (ci, f) => ci ? `95% CI ${f(ci[0])} to ${f(ci[1])}` : '';
function hbars(rows, opts = {}) {
  const max = opts.max || Math.max(...rows.map(r => r.v), 1e-9);
  return `<div class="ev-hb">${rows.map((r, i) => {
    const w = Math.max(0, Math.min(100, r.v / max * 100)).toFixed(1);
    const inner = `<div class="lab"><span>${r.label}</span><span>${r.text}</span></div><div class="tr"><i style="--w:${w}%;${r.color ? '--bar:' + r.color : ''}"></i></div>`;
    return r.btn ? `<button type="button" class="r ${r.cls || ''}" data-i="${i}" ${r.attr || ''}>${inner}</button>` : `<div class="r ${r.cls || ''}">${inner}</div>`;
  }).join('')}</div>`;
}
function radio(el, onPick) {
  const bs = $$('button', el);
  bs.forEach((b, i) => {
    b.addEventListener('click', () => { bs.forEach(x => { x.setAttribute('aria-checked', x === b); x.tabIndex = x === b ? 0 : -1; }); onPick(b.dataset.v, b); });
    b.addEventListener('keydown', e => {
      const d = (e.key === 'ArrowRight' || e.key === 'ArrowDown') ? 1 : (e.key === 'ArrowLeft' || e.key === 'ArrowUp') ? -1 : 0;
      if (d) { e.preventDefault(); const n = bs[(i + d + bs.length) % bs.length]; n.focus(); n.click(); }
    });
  });
}
const radioBtns = (items, sel) => items.map(([v, l, sub]) => `<button type="button" role="radio" data-v="${v}" aria-checked="${v === sel}" tabindex="${v === sel ? 0 : -1}">${l}${sub ? `<small>${sub}</small>` : ''}</button>`).join('');

/* ====================================================================== */
/* VIEW 1: transit vs car gap                                              */
/* ====================================================================== */
const GM = {
  gap: { key: 'gap_min', label: 'Minutes transit is slower than car', lo: 20, hi: 60, fmt: v => Math.round(v) + ' min', hiTxt: '60+ min' },
  unreach: { key: 'unreach', label: 'Trips with no transit path at all', lo: 0, hi: .8, fmt: v => Math.round(v * 100) + '%', hiTxt: '80%+' },
  walk: { key: 'walk_min', label: 'Median walking minutes per trip', lo: 11, hi: 24, fmt: v => Math.round(v) + ' min', hiTxt: '24+ min' }
};
const BOUNDS = [
  ['base', 'As measured', null],
  ['waits_halved', 'Waiting times halved', 'waits_halved'],
  ['zero_wait_perfect_connections', 'Zero waiting (perfect connections)', 'zero_wait_perfect_connections'],
  ['zero_wait_and_car_plus5min_parking', 'Zero waiting, car needs +5 min parking', 'zero_wait_and_car_plus5min_parking'],
  ['zero_wait_and_car_at_slow_end', 'Zero waiting, car at slow end of range', 'zero_wait_and_car_at_slow_end'],
  ['zero_wait_zero_transfer_walk_car_slow_end', 'Best case: zero wait, zero transfer walk, car slow', 'zero_wait_zero_transfer_walk_car_slow_end']
];
const SENS = [['K1', '1 nearest stop'], ['K3', '3 nearest (base)'], ['K5', '5 nearest'], ['R800', 'All stops within 800 m street'], ['SL800', 'Planner rule: walk up to 800 m, straight line x 1.3']];
const COMP = [['acc', 'Walk to first stop', '--ev-teal'], ['wait', 'Waiting at stops', '--accent'], ['iv', 'In vehicle', '--ev-iv'], ['xfer_walk', 'Walking between transfers', '--ev-teal2'], ['egr', 'Walk to destination', '--ev-teal3']];

async function showGap(tok) {
  const [sum, dist, od] = await Promise.all([load('gap_summary.json'), load('gap_districts.geojson'), load('gap_od.geojson')]);
  if (tok !== token) return;
  if (!sum && !dist) { body().innerHTML = unavailable('Transit vs car gap', ['gap_summary.json', 'gap_districts.geojson']); return; }
  const H = sum && sum.headline, CI = (sum && sum.headline_ci) || {};
  let html = `<div class="ev-view"><h2 class="ev-h">Transit vs car gap</h2>`;
  if (H) html += `<p class="ev-lede">For <strong>${num(H.n_trips)} surveyed trips</strong> we compared door-to-door transit with driving the same trip. The car wins almost everywhere, and the gap survives optimistic assumptions.</p><p class="ev-note">Walking here follows the street network to any of the 3 nearest stops within 1,500 m. The Plan tab uses a simpler rule (walk up to 800 m, measured as straight line &times; 1.3), and the coverage figures use plain straight-line distance. Transit times are modelled from the 2018-19 survey, car times from TomTom; neither is observed.</p>
    <div class="ev-kpis" role="group" aria-label="Headline results">
      ${kpi(pct(H.car_faster_share, 1), 'Car is faster', 'of routable trips', ciTxt(CI.car_faster_share, v => pct(v, 1)), 'hero')}
      ${kpi(Math.round(H.median_gap_min) + '<small>min</small>', 'Slower by transit', 'median, ' + H.median_ratio.toFixed(1) + '× the car time', ciTxt(CI.median_gap_min, v => v.toFixed(1)))}
      ${kpi(pct(H.transfer_share), 'Need a transfer', H.two_plus_transfers != null ? pct(H.two_plus_transfers) + ' need two or more' : '', ciTxt(CI.transfer_share, v => pct(v, 1)))}
      ${kpi(pct(H.share_unreachable_K3), 'No transit path', 'at all, of all surveyed trips', '')}
    </div>`;
  if (dist) html += `<div class="card ev-card"><div class="ev-card-h"><h3>Where is the gap largest?</h3></div>
      <div class="eyebrow" id="gapMetricL">Colour districts by</div>
      <div class="ev-seg" role="radiogroup" aria-labelledby="gapMetricL" id="gapMetric">${radioBtns([['gap', 'Gap', 'minutes'], ['unreach', 'No path', 'share'], ['walk', 'Walking', 'minutes']], ST.gap.metric)}</div>
      <div id="gapLegend" aria-live="polite"></div>
      ${od ? `<div class="ev-row-sw"><div><b id="odL">Origin-destination flows</b><small>Width = trips, colour = gap (same scale)</small></div><span class="switch-hit"><button type="button" class="switch" role="switch" id="odSw" aria-labelledby="odL" aria-checked="${ST.gap.od}"></button></span></div>` : ''}
      <p class="ev-note">Hover or tap a district for the numbers. Origin = where trips start; the first district-level sample can be small, so n is shown.</p></div>`;
  if (sum && sum.components_median_min) {
    const c = sum.components_median_min, tot = COMP.reduce((a, [k]) => a + (c[k] || 0), 0);
    html += `<div class="card ev-card"><div class="ev-card-h"><h3>Where the door-to-door time goes</h3></div>
      <div class="ev-sub">Median minutes per component of a transit trip (sums to about ${Math.round(tot)} min).</div>
      <div class="ev-stack" role="img" aria-label="Stacked bar of median door-to-door components: ${COMP.map(([k, l]) => l + ' ' + c[k].toFixed(1) + ' minutes').join(', ')}">${COMP.map(([k, l, v]) => `<i style="flex:${c[k]} 1 0;background:var(${v})"></i>`).join('')}</div>
      <div class="ev-legend-rows">${COMP.map(([k, l, v]) => `<div class="ev-lr"><i style="background:var(${v})"></i><span>${l}</span><b>${c[k].toFixed(1)} min</b></div>`).join('')}</div>
      <div class="ev-total"><span>Waiting plus transfer walking</span><b>${(c.wait + c.xfer_walk).toFixed(0)} min, ${pct((c.wait + c.xfer_walk) / tot)} of the trip</b></div></div>`;
  }
  if (sum && sum.bounds && H) {
    const rows = BOUNDS.map(([k, l, bk]) => {
      const b = bk ? sum.bounds[bk] : { car_faster_share: H.car_faster_share, median_gap_min: H.median_gap_min };
      if (!b || !isNum(b.car_faster_share)) return null;
      return { label: l, v: b.car_faster_share * 100, text: pct(b.car_faster_share, 1) + (isNum(b.median_gap_min) ? ` <em>&middot; ${Math.round(b.median_gap_min)} min</em>` : ''), color: k === 'base' ? 'var(--accent)' : 'var(--ev-iv)' };
    }).filter(Boolean);
    const worst = Math.min(...rows.map(r => r.v));
    html += `<div class="card ev-card"><div class="ev-card-h"><h3>Does it survive optimistic assumptions?</h3></div>
      <div class="ev-sub">Share of trips where the car is still faster, as we give transit an ever better day. Scale starts at zero.</div>
      ${hbars(rows, { max: 100 })}
      <p class="ev-note">Even in the most generous case, the car is faster for <strong>${Math.round(worst)}%</strong> of trips. Median gap in minutes shown after the share.</p></div>`;
  }
  if (sum && sum.sensitivity) {
    html += `<div class="card ev-card"><div class="ev-card-h"><h3>Is it the stop-matching rule?</h3></div>
      <div class="ev-sub">Same trips, five ways of choosing which stops a rider may walk to.</div>
      <table class="ev-table"><caption class="sr">Sensitivity to candidate stop rule</caption><thead><tr><th scope="col">Rule</th><th scope="col">Feasible</th><th scope="col">Transfer</th><th scope="col">Median</th></tr></thead><tbody>
      ${SENS.filter(([k]) => sum.sensitivity[k]).map(([k, l]) => { const s = sum.sensitivity[k]; return `<tr class="${k === 'K3' ? 'base' : ''}"><td>${l}</td><td>${pct(s.share_feasible)}</td><td>${pct(s.transfer_share)}</td><td>${Math.round(s.median_total_min)} min</td></tr>`; }).join('')}</tbody></table>
      <p class="ev-note">Looser rules shave minutes off the median but car-faster stays at ${pct(Math.min(...SENS.filter(([k]) => sum.sensitivity[k]).map(([k]) => sum.sensitivity[k].car_faster_share)), 1)} or more.</p></div>`;
  }
  const P = sum && sum.price_of_fast_access;
  if (P) {
    const modeL = { private_car: 'Private car', taxi: 'Taxi / ride-hail', tuktuk: 'Tuk-tuk', private_motorcycle: 'Motorcycle' };
    const rows = Object.entries(P.median_by_mode || {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => ({ label: modeL[k] || k, v, text: v.toFixed(2) + ' EGP/min <em>&middot; n=' + (P.n_by_mode ? P.n_by_mode[k] : '?') + '</em>', color: 'var(--ev-purple)' }));
    html += `<div class="card ev-card"><div class="ev-card-h"><h3>The price of fast access</h3></div>
      <div class="ev-big"><b>${P.median_egp_per_min_saved.toFixed(2)}</b><span>EGP per minute saved${P.ci95_median ? ' (95% CI ' + P.ci95_median[0].toFixed(2) + ' to ' + P.ci95_median[1].toFixed(2) + ')' : ''}</span></div>
      <div class="ev-sub">Among ${num(P.n_fast_mode_trips)} trips made by a faster mode, the typical rider saves <strong>${Math.round(P.median_minutes_saved)} min</strong> and pays <strong>${Math.round(P.median_extra_egp)} EGP</strong> more than transit. By mode:</div>
      ${hbars(rows)}
      ${P.sensitivity ? `<p class="ev-note">Cost inputs: taxi = the Cairo white-taxi meter tariff of March 2026 (15 EGP + 4 EGP/km, waiting excluded); tuk-tuk, motorcycle and car running costs are <strong>assumed</strong> (no tariff exists); microbus fares are estimated. If costs are 40% lower the median is ${P.sensitivity['cost_x0.6'].toFixed(2)} EGP/min; if 40% higher, ${P.sensitivity['cost_x1.4'].toFixed(2)}.${P.sensitivity.taxi_at_ridehail_quote ? ` With taxis at ride-hailing app prices (about twice the meter) the taxi figure is ${P.sensitivity.taxi_at_ridehail_quote.median_taxi.toFixed(2)}.` : ''}</p>` : ''}</div>`;
  }
  if (sum && sum.caveats) html += `<div class="card ev-card warn"><div class="ev-card-h"><h3>Read with care</h3></div><p class="ev-sub" style="margin:0;color:var(--text)">${esc(sum.caveats)}</p>${sum.car_model ? `<p class="ev-note">Car-time model: cross-validated error ${sum.car_model.cv_mape_pct.toFixed(0)}% (R&sup2; ${sum.car_model.cv_r2_log.toFixed(2)} on logs), 90% intervals about ±${sum.car_model.conformal90_halfwidth_pct.toFixed(0)}%.</p>` : ''}</div>`;
  html += '</div>';
  body().innerHTML = html;
  if (H) live(`Transit is slower than the car for ${pct(H.car_faster_share, 1)} of routable trips, by a median of ${Math.round(H.median_gap_min)} minutes.`);
  if (!dist) return;
  const setMetric = (m) => { ST.gap.metric = m; gapLegend(); if (map.getLayer('ev-gap-fill')) map.setPaintProperty('ev-gap-fill', 'fill-color', gapFill()); };
  radio($('#gapMetric'), setMetric);
  const sw = $('#odSw');
  if (sw) sw.addEventListener('click', () => { ST.gap.od = !ST.gap.od; sw.setAttribute('aria-checked', ST.gap.od); ['ev-od-case', 'ev-od'].forEach(l => map.getLayer(l) && map.setLayoutProperty(l, 'visibility', ST.gap.od ? 'visible' : 'none')); });
  gapLegend();
  const build = () => gapLayers(dist, od);
  VIEWS.find(v => v.id === 'gap').map = build; build();
  fit(coreBox(dist));
}
function markBig(fc) {
  return { type: 'FeatureCollection', features: fc.features.map(f => { const b = bboxOf([f]); return { ...f, properties: { ...f.properties, big: (b[2] - b[0] > .5 || b[3] - b[1] > .5) } }; }) };
}
const coreBox = fc => bboxOf(fc.features.filter(f => { const b = bboxOf([f]); return b[2] - b[0] <= .5 && b[3] - b[1] <= .5; }));
function gapFill() {
  const m = GM[ST.gap.metric];
  return ['case', ['==', ['typeof', ['get', m.key]], 'number'], rampExpr(['get', m.key], m.lo, m.hi), '#9aa0a6'];
}
function gapLegend() {
  const m = GM[ST.gap.metric], el = $('#gapLegend'); if (!el) return;
  el.innerHTML = `<div class="eyebrow" style="margin-top:12px">${m.label}</div><div class="ev-ramp" role="img" aria-label="Colour scale from ${m.fmt(m.lo)} (light in the light theme) to ${m.hiTxt}"></div><div class="ev-ramp-l"><span>${m.fmt(m.lo)}</span><span>${m.fmt((m.lo + m.hi) / 2)}</span><span>${m.hiTxt}</span></div><div class="ev-nodata"><i></i>No data (too few trips)</div>`;
  live('Map now coloured by ' + m.label.toLowerCase());
}
function gapPop(p) {
  const f = (v, g) => isNum(v) ? g(v) : 'n/a';
  return `<div class="ev-pop"><b>${esc(p.name)}</b><div class="s">${num(p.n)} trips start here</div><dl><dt>Slower than car</dt><dd>${f(p.gap_min, v => Math.round(v) + ' min')}</dd><dt>Time ratio</dt><dd>${f(p.ratio, v => v.toFixed(1) + '×')}</dd><dt>No transit path</dt><dd>${f(p.unreach, v => Math.round(v * 100) + '%')}</dd><dt>Need a transfer</dt><dd>${f(p.transfers, v => Math.round(v * 100) + '%')}</dd><dt>Walking</dt><dd>${f(p.walk_min, v => Math.round(v) + ' min')}</dd></dl></div>`;
}
function gapLayers(dist, od) {
  const dark = C.theme() === 'dark';
  dist = markBig(dist);
  addSrc('ev-gap', dist);
  addLyr({ id: 'ev-gap-fill', type: 'fill', source: 'ev-gap', paint: { 'fill-color': gapFill(), 'fill-opacity': ['case', ['get', 'big'], .16, dark ? .8 : .74] } }, underLines());
  addLyr({ id: 'ev-gap-line', type: 'line', source: 'ev-gap', paint: { 'line-color': outlineCol(), 'line-width': 1, 'line-opacity': .8 } }, underLines());
  addLyr({ id: 'ev-gap-hl', type: 'line', source: 'ev-gap', filter: ['==', ['get', 'name'], ''], paint: { 'line-color': dark ? '#fff' : '#14110c', 'line-width': 2.6 } });
  if (od && od.features && od.features.length) {
    const vis = ST.gap.od ? 'visible' : 'none', m = GM.gap;
    addSrc('ev-od', od);
    const w = ['interpolate', ['linear'], ['get', 'n'], 10, 2, 30, 3.6, 80, 7];
    addLyr({ id: 'ev-od-case', type: 'line', source: 'ev-od', layout: { 'line-cap': 'round', visibility: vis }, paint: { 'line-color': outlineCol(), 'line-width': ['+', w, 3], 'line-opacity': .9 } });
    addLyr({ id: 'ev-od', type: 'line', source: 'ev-od', layout: { 'line-cap': 'round', visibility: vis }, paint: { 'line-color': rampExpr(['get', 'gap_min'], m.lo, m.hi), 'line-width': w, 'line-opacity': 1 } });
  }
  const hit = e => {
    if (map.getLayer('ev-od') && map.getLayoutProperty('ev-od', 'visibility') === 'visible') {
      const f = map.queryRenderedFeatures([[e.point.x - 5, e.point.y - 5], [e.point.x + 5, e.point.y + 5]], { layers: ['ev-od'] })[0];
      if (f) return { kind: 'od', p: f.properties };
    }
    const f = map.queryRenderedFeatures(e.point, { layers: ['ev-gap-fill'] })[0];
    return f ? { kind: 'd', p: f.properties } : null;
  };
  const show = e => {
    const h = hit(e);
    map.getCanvas().style.cursor = h ? 'pointer' : '';
    map.setFilter('ev-gap-hl', ['==', ['get', 'name'], h && h.kind === 'd' ? h.p.name : '']);
    if (!h) { popup(null); return; }
    if (h.kind === 'od') { const p = h.p; popup(e.lngLat, `<div class="ev-pop"><b>${esc(p.o)} &rarr; ${esc(p.d)}</b><div class="s">${num(p.n)} trips</div><dl><dt>Slower than car</dt><dd>${Math.round(p.gap_min)} min</dd><dt>Time ratio</dt><dd>${(+p.ratio).toFixed(1)}×</dd><dt>No transit path</dt><dd>${Math.round(p.unreach * 100)}%</dd></dl></div>`); }
    else popup(e.lngLat, gapPop(h.p));
  };
  onMap('mousemove', null, show); onMap('click', null, show);
}

/* ====================================================================== */
/* VIEW 2: time of day                                                     */
/* ====================================================================== */
function todChart(T) {
  const W = 340, H = 236, ml = 40, mr = 10, mt = 14, mb = 28, y0 = .74, y1 = 1.2, xa = 3, xb = 22;
  const base = T.profile['13'].median_ratio;
  const rows = Object.keys(T.profile).map(Number).sort((a, b) => a - b).map(h => { const p = T.profile[h]; return { h, m: p.median_ratio / base, lo: p.ci_lo / base, hi: p.ci_hi / base }; });
  const tfc = Object.entries(T.tfc_raw_profile_vs_midday || {}).map(([k, v]) => ({ h: +k, m: v })).sort((a, b) => a.h - b.h);
  const x = h => ml + (h - xa) / (xb - xa) * (W - ml - mr), y = v => mt + (y1 - v) / (y1 - y0) * (H - mt - mb);
  const line = pts => pts.map((p, i) => (i ? 'L' : 'M') + x(p.h).toFixed(1) + ' ' + y(p.m).toFixed(1)).join('');
  const band = 'M' + rows.map(r => x(r.h).toFixed(1) + ' ' + y(r.hi).toFixed(1)).join('L') + 'L' + rows.slice().reverse().map(r => x(r.h).toFixed(1) + ' ' + y(r.lo).toFixed(1)).join('L') + 'Z';
  const ticks = [.8, .9, 1, 1.1, 1.2], hx = [6, 9, 12, 15, 18, 21];
  const peak = rows.reduce((a, b) => b.m > a.m ? b : a), t8 = rows.find(r => r.h === 8), f8 = tfc.find(t => t.h === 8);
  const lab = v => v === 1 ? 'midday' : sgn((v - 1) * 100) + '%';
  const sum = `Line chart of travel time relative to 13:00 by hour. Measured TomTom traffic rises from ${sgn((rows[0].m - 1) * 100)}% at 03:00 to ${sgn((peak.m - 1) * 100)}% at ${peak.h}:00, the daily peak. The older TfC profile instead shows mornings about ${Math.round((1 - (f8 ? f8.m : 1)) * 100)}% faster than midday.`;
  const svg = `<svg class="ev-chart" id="todSvg" viewBox="0 0 ${W} ${H}" role="img" aria-labelledby="todT todD"><title id="todT">Travel time relative to midday, by hour of day</title><desc id="todD">${esc(sum)}</desc>
    ${ticks.map(v => `<line class="gl ${v === 1 ? 'zero' : ''}" x1="${ml}" x2="${W - mr}" y1="${y(v)}" y2="${y(v)}"/><text x="${ml - 6}" y="${y(v) + 3.5}" text-anchor="end">${lab(v)}</text>`).join('')}
    ${hx.map(h => `<text class="ax" x="${x(h)}" y="${H - 8}" text-anchor="middle">${String(h).padStart(2, '0')}:00</text>`).join('')}
    <path class="band" d="${band}"/>
    <path class="tf" d="${line(tfc)}"/>
    ${tfc.map(t => `<rect class="dot2" x="${x(t.h) - 2.6}" y="${y(t.m) - 2.6}" width="5.2" height="5.2" rx="1"/>`).join('')}
    <path class="tt" d="${line(rows)}"/>
    ${rows.map(r => `<circle class="dot" cx="${x(r.h)}" cy="${y(r.m)}" r="3"/>`).join('')}
    ${f8 && t8 ? `<line class="brk" x1="${x(8) + 7}" x2="${x(8) + 7}" y1="${y(f8.m)}" y2="${y(t8.m)}"/><line class="brk" x1="${x(8) + 4}" x2="${x(8) + 10}" y1="${y(f8.m)}" y2="${y(f8.m)}"/><line class="brk" x1="${x(8) + 4}" x2="${x(8) + 10}" y1="${y(t8.m)}" y2="${y(t8.m)}"/><g class="badge"><circle cx="${x(8) + 20}" cy="${(y(f8.m) + y(t8.m)) / 2}" r="8.5"/><text x="${x(8) + 20}" y="${(y(f8.m) + y(t8.m)) / 2 + 3.7}">2</text></g>` : ''}
    <g class="badge"><circle cx="${x(peak.h)}" cy="${y(peak.hi) - 13}" r="8.5"/><text x="${x(peak.h)}" y="${y(peak.hi) - 9.3}">1</text></g>
    <line class="guide" id="todGuide" x1="0" x2="0" y1="${mt}" y2="${H - mb}"/>
    <rect id="todHit" x="${ml}" y="${mt}" width="${W - ml - mr}" height="${H - mt - mb}" fill="transparent"/></svg>`;
  return { svg, rows, tfc, x, base, peak, t8, f8, xa, xb, ml, mr, W };
}
function interp(pts, h) {
  if (!pts.length || h < pts[0].h || h > pts[pts.length - 1].h) return null;
  for (let i = 1; i < pts.length; i++) if (h <= pts[i].h) { const a = pts[i - 1], b = pts[i], t = (h - a.h) / (b.h - a.h); return a.m + (b.m - a.m) * t; }
  return pts[pts.length - 1].m;
}
async function showTod(tok) {
  const T = await load('tod.json'); if (tok !== token) return;
  if (!T || !T.profile) { body().innerHTML = unavailable('Time of day', ['tod.json']); return; }
  const ch = todChart(T), V = T.validation || {};
  const vrows = [['free_flow_only', 'Free-flow only'], ['old_5point_profile_on_night_time', 'Old 5-point profile'], ['hourly_median_multiplier', 'Hourly median multiplier'], ['coarseETA_hour_x_percentile', 'Hour × percentile ETA']].filter(([k]) => V[k]);
  const peakPct = (ch.peak.m - 1) * 100, mornGap = ch.f8 && ch.t8 ? (ch.t8.m - ch.f8.m) * 100 : null;
  const corr = T.tfc_vs_tomtom_corridor_congestion_corr;
  let html = `<div class="ev-view"><h2 class="ev-h">Time of day</h2>
    <p class="ev-lede">Measured traffic from <strong>${T.n_corridors} corridors</strong> says the worst hour is <strong>${ch.peak.h - 1}-${ch.peak.h}h</strong>, about <strong>${Math.round(peakPct)}% slower than midday</strong>. The older raw profile gets the mornings wrong.</p>
    <div class="card ev-card"><div class="ev-card-h"><h3>Travel time vs midday (13:00 = 0)</h3></div>
      ${ch.svg}
      <div class="ev-key"><span><i></i>TomTom measured</span><span><i class="b"></i>95% interval</span><span><i class="d"></i>TfC raw profile (old)</span></div>
      <div class="ev-read" id="todRead" aria-live="off"></div>
      <ul class="ev-callouts">
        <li><b class="n">1</b><span><strong>Peak at ${ch.peak.h - 1}-${ch.peak.h}h:</strong> traffic adds ${Math.round(peakPct)}% to midday run times. Night (03:00) is ${Math.round((1 - ch.rows[0].m) * 100)}% quicker.</span></li>
        ${mornGap != null ? `<li><b class="n">2</b><span><strong>Morning disagreement:</strong> at 08:00 the old profile says ${Math.round((1 - ch.f8.m) * 100)}% faster than midday, TomTom says about the same (${sgn((ch.t8.m - 1) * 100)}%): a ${Math.round(mornGap)}-point gap.</span></li>` : ''}
      </ul>
      <details class="ev-data"><summary>Show data table</summary><table class="ev-table"><thead><tr><th scope="col">Hour</th><th scope="col">TomTom</th><th scope="col">95% interval</th><th scope="col">TfC raw</th></tr></thead><tbody>${ch.rows.map(r => { const t = ch.tfc.find(q => q.h === r.h); return `<tr><td>${String(r.h).padStart(2, '0')}:00</td><td>${sgn((r.m - 1) * 100, 1)}%</td><td>${sgn((r.lo - 1) * 100, 0)} to ${sgn((r.hi - 1) * 100, 0)}%</td><td>${t ? sgn((t.m - 1) * 100, 0) + '%' : '-'}</td></tr>`; }).join('')}</tbody></table></details>
    </div>`;
  if (vrows.length) {
    const rows = vrows.map(([k, l], i) => ({ label: l, v: V[k].MAPE_pct, text: V[k].MAPE_pct.toFixed(1) + '%', color: i === vrows.length - 1 ? 'var(--accent)' : 'var(--muted)', cls: i === vrows.length - 1 ? 'sel' : '' }));
    html += `<div class="card ev-card"><div class="ev-card-h"><h3>How well does each model predict trip time?</h3></div>
      <div class="ev-sub">Mean absolute percentage error on held-out trips. Lower is better.</div>${hbars(rows, { max: 10 })}
      ${V.conformal90 ? `<p class="ev-note">Prediction intervals: the 90% band is about ±${V.conformal90.halfwidth_pct.toFixed(0)}% and covers <strong>${pct(V.conformal90.coverage_mean)}</strong> of trips on average (target 90%).</p>` : ''}
      ${corr ? `<p class="ev-note">Corridor by corridor, the old congestion ranking and TomTom agree about as well as chance (Spearman ${corr.am_peak08.spearman.toFixed(2)} at 08h, ${corr.pm_peak17.spearman.toFixed(2)} at 17h).</p>` : ''}</div>`;
  }
  html += `<div class="card ev-card"><div class="ev-card-h"><h3>Try it in the planner</h3></div><div class="ev-sub">Departure at the worst hour, 17:30, to see how the evening peak changes your journey.</div>
      <button type="button" class="ev-btn" id="todUse">Use 17:30 in planner <span aria-hidden="true">&rarr;</span></button></div>
    <div class="card ev-card warn"><div class="ev-card-h"><h3>Honest limitation</h3></div><p class="ev-sub" style="margin:0;color:var(--text)">Each route still has one headway all day. The hourly profile only changes <strong>run times</strong>, so waiting times in the evening peak and at night are not modelled yet.</p></div></div>`;
  body().innerHTML = html;
  live(`Measured traffic peaks at ${ch.peak.h} hours, ${Math.round(peakPct)} percent slower than midday.`);
  VIEWS.find(v => v.id === 'tod').map = null;
  $('#todUse').addEventListener('click', () => { C.setTime(63000); C.selectTab('plan'); live('Planner departure set to 17:30.'); });
  const svg = $('#todSvg'), hit = $('#todHit'), guide = $('#todGuide'), read = $('#todRead');
  const say = h => {
    const r = ch.rows.reduce((a, b) => Math.abs(b.h - h) < Math.abs(a.h - h) ? b : a), t = interp(ch.tfc, r.h);
    guide.setAttribute('x1', ch.x(r.h)); guide.setAttribute('x2', ch.x(r.h)); guide.style.opacity = .55;
    read.innerHTML = `<b>${String(r.h).padStart(2, '0')}:00</b> &middot; TomTom <b>${sgn((r.m - 1) * 100, 1)}%</b> (${sgn((r.lo - 1) * 100)} to ${sgn((r.hi - 1) * 100)}%) &middot; old TfC profile <b>${t == null ? 'no data' : sgn((t - 1) * 100) + '%'}</b>`;
  };
  const at = e => { const b = svg.getBoundingClientRect(), vx = (e.clientX - b.left) / b.width * ch.W; say(ch.xa + (vx - ch.ml) / (ch.W - ch.ml - ch.mr) * (ch.xb - ch.xa)); };
  hit.addEventListener('pointermove', at); hit.addEventListener('pointerdown', at);
  say(ch.peak.h);
}

/* ====================================================================== */
/* VIEW 3: disruption                                                      */
/* ====================================================================== */
const SCN = [
  { id: 'm1', pre: 'Metro line 1 down', chip: 'Line 1', key: 'l_m1', metro: 'METRO_L1', grp: 'metro', name: 'Metro line 1 down' },
  { id: 'm2', pre: 'Metro line 2 down', chip: 'Line 2', key: 'l_m2', metro: 'METRO_L2', grp: 'metro', name: 'Metro line 2 down' },
  { id: 'm3', pre: 'Metro line 3 down', chip: 'Line 3', key: 'l_m3', metro: 'METRO_L3', grp: 'metro', name: 'Metro line 3 down' },
  { id: 'trunk', pre: 'Downtown metro trunk', chip: 'Tahrir trunk', key: 'l_trunk', grp: 'metro', name: 'Downtown metro trunk closed' },
  { id: 'b1', pre: 'Bus corridor 1', chip: 'Corridor 1', key: 'l_b1', corr: 'corr1', grp: 'bus', name: 'Bus corridor 1 blocked' },
  { id: 'b2', pre: 'Bus corridor 2', chip: 'Corridor 2', key: 'l_b2', corr: 'corr2', grp: 'bus', name: 'Bus corridor 2 blocked' },
  { id: 'b3', pre: 'Bus corridor 3', chip: 'Corridor 3', key: 'l_b3', corr: 'corr3', grp: 'bus', name: 'Bus corridor 3 blocked' },
  { id: 'b4', pre: 'Bus corridor 4', chip: 'Corridor 4', key: 'l_b4', corr: 'corr4', grp: 'bus', name: 'Bus corridor 4 blocked' }
];
const PROF = [['general', 'General', 'all riders'], ['step_free', 'Step-free', 'wheelchair, pram'], ['slow_walker', 'Slow walkers', 'elderly, child proxy']];
const PROFC = { general: 'var(--ev-blue)', step_free: 'var(--accent)', slow_walker: 'var(--ev-purple)' };
let FD = null;
const frow = (prof, scn) => FD.table.find(r => r.profile === prof && r.scenario.startsWith(scn.pre));

async function showFail(tok) {
  const [D, cells] = await Promise.all([load('disruption.json'), load('disruption_cells.geojson')]);
  if (tok !== token) return;
  if (!D || !D.table) { body().innerHTML = unavailable('If it fails', ['disruption.json']); return; }
  FD = D; FD.cells = cells;
  const busMax = Math.max(...SCN.filter(s => s.grp === 'bus').flatMap(s => PROF.map(([p]) => (frow(p, s) || {}).pct_loss || 0)));
  const m1sf = frow('step_free', SCN[0]), m2sf = frow('step_free', SCN[1]), m1g = frow('general', SCN[0]);
  const chip = s => `<button type="button" role="radio" data-v="${s.id}" aria-checked="${s.id === ST.fail.scn}" tabindex="${s.id === ST.fail.scn ? 0 : -1}">${s.chip}</button>`;
  body().innerHTML = `<div class="ev-view"><h2 class="ev-h">If it fails</h2>
    <p class="ev-lede">What happens to how many people a rider can reach in <strong>45 minutes</strong> when one piece of the network goes down? Pick a failure and a rider type.</p>
    <div class="ev-msg"><strong>The metro is a single point of failure for step-free riders.</strong> ${m1sf && m2sf && m1g ? `Losing line 1 or 2 cuts their reach by ${Math.round(m1sf.pct_loss)} to ${Math.round(m2sf.pct_loss)}%, against ${Math.round(m1g.pct_loss)}% for the general rider.` : ''} A blocked bus corridor costs the network under ${(Math.ceil(busMax * 2) / 2).toFixed(1)}%: the microbus and bus network is redundant.</div>
    <div class="card ev-card">
      <div class="ev-grp"><div class="eyebrow" id="scL1">Metro fails</div><div class="ev-chips" role="radiogroup" aria-labelledby="scL1" id="scMetro">${SCN.filter(s => s.grp === 'metro').map(chip).join('')}</div></div>
      <div class="ev-grp"><div class="eyebrow" id="scL2">Bus corridor blocked (500 m)</div><div class="ev-chips" role="radiogroup" aria-labelledby="scL2" id="scBus">${SCN.filter(s => s.grp === 'bus').map(chip).join('')}</div></div>
      <div class="ev-grp"><div class="eyebrow" id="prL">Rider profile</div><div class="ev-seg" role="radiogroup" aria-labelledby="prL" id="prSeg">${radioBtns(PROF, ST.fail.prof)}</div></div>
    </div>
    <div id="flDyn" class="ev-view"></div></div>`;
  const pickS = v => { ST.fail.scn = v; ['scMetro', 'scBus'].forEach(id => $$('#' + id + ' button').forEach(b => { const on = b.dataset.v === v; b.setAttribute('aria-checked', on); b.tabIndex = on ? 0 : -1; })); failDraw(true); };
  radio($('#scMetro'), pickS); radio($('#scBus'), pickS);
  radio($('#prSeg'), v => { ST.fail.prof = v; failDraw(false); });
  VIEWS.find(v => v.id === 'fail').map = () => failLayers(false);
  failDraw(true, true);
}
function failDraw(mapToo, first) {
  const s = SCN.find(x => x.id === ST.fail.scn), prof = ST.fail.prof, r = frow(prof, s), pl = PROF.find(p => p[0] === prof)[1];
  const el = $('#flDyn'); if (!el) return;
  if (!r) { el.innerHTML = '<div class="card ev-card warn"><p class="ev-sub" style="margin:0">No result for this scenario.</p></div>'; return; }
  // grouped bars by profile for chosen scenario
  const vals = PROF.map(([p, l]) => ({ p, l, v: (frow(p, s) || {}).pct_loss || 0 }));
  const W = 340, H = 190, ml = 8, mr = 8, mt = 22, mb = 36, ymax = Math.max(45, Math.ceil(Math.max(...vals.map(v => v.v)) / 5) * 5 + 5);
  const bw = 62, gap = (W - ml - mr - bw * 3) / 4, y = v => mt + (ymax - v) / ymax * (H - mt - mb);
  const gl = [0, ymax / 2, ymax].map(v => `<line class="gl" x1="${ml}" x2="${W - mr}" y1="${y(v)}" y2="${y(v)}"/>`).join('');
  const bars = vals.map((b, i) => { const x = ml + gap + i * (bw + gap), top = y(b.v), sel = b.p === prof; return `<g><rect class="bar" x="${x}" y="${top}" width="${bw}" height="${Math.max(1, H - mb - top)}" rx="6" fill="${PROFC[b.p]}" opacity="${sel ? 1 : .55}"/>${sel ? `<rect x="${x - 3}" y="${top - 3}" width="${bw + 6}" height="${Math.max(1, H - mb - top) + 3}" rx="8" fill="none" stroke="var(--text)" stroke-width="1.5"/>` : ''}<text class="val" x="${x + bw / 2}" y="${top - 6}" text-anchor="middle">${b.v < .05 ? '0%' : MINUS + b.v.toFixed(b.v < 10 ? 1 : 0) + '%'}</text><text x="${x + bw / 2}" y="${H - 18}" text-anchor="middle" style="fill:var(--text);font-weight:600">${b.l}</text></g>`; }).join('');
  const sum = `Bar chart of lost 45-minute reach under ${s.name}: ${vals.map(v => v.l + ' ' + v.v.toFixed(1) + ' percent').join(', ')}.`;
  // all scenarios for chosen profile
  const all = SCN.map(sc => { const q = frow(prof, sc) || {}; return { label: sc.chip + (sc.grp === 'metro' ? '' : ''), v: q.pct_loss || 0, text: (q.pct_loss || 0) < .05 ? '0%' : MINUS + (q.pct_loss || 0).toFixed((q.pct_loss || 0) < 10 ? 1 : 0) + '%', color: sc.grp === 'metro' ? 'var(--ev-sig)' : 'var(--ev-teal2)', btn: true, cls: sc.id === s.id ? 'sel' : 'dim', attr: `data-v="${sc.id}" aria-label="${esc(sc.name)}, ${(q.pct_loss || 0).toFixed(1)} percent loss"` }; });
  const allMax = Math.max(45, ...FD.table.map(t => t.pct_loss));
  el.innerHTML = `<div class="ev-kpis k3" role="group" aria-label="Impact for ${esc(pl)} riders">
      ${kpi(MINUS + r.pct_loss.toFixed(r.pct_loss < 10 ? 1 : 0) + '%', 'Reach lost', 'within 45 min')}
      ${kpi(pct(r.share_pop_losing_gt10pct), 'Lose >10%', short(r.pop_losing_gt10pct) + ' people')}
      ${kpi(pct(r.share_pop_losing_gt50pct, r.share_pop_losing_gt50pct < .01 ? 1 : 0), 'Lose >50%', 'of reach')}
    </div>
    <div class="card ev-card"><div class="ev-card-h"><h3>${esc(s.name)}</h3></div><div class="ev-sub">Share of 45-minute reach lost, by rider profile. Mean reach for ${esc(pl.toLowerCase())} riders falls from ${short(r.base_mean_reach)} to ${short(r.mean_reach)} people.</div>
      <svg class="ev-chart" viewBox="0 0 ${W} ${H}" role="img" aria-labelledby="flT flD" style="margin-top:8px"><title id="flT">Lost 45-minute reach by rider profile</title><desc id="flD">${esc(sum)}</desc>${gl}${bars}</svg></div>
    <div class="card ev-card"><div class="ev-card-h"><h3>All failures, ${esc(pl.toLowerCase())} riders</h3></div><div class="ev-sub">Metro failures in red, bus corridors in green. Tap a row to see it on the map.</div>${hbars(all, { max: allMax })}</div>
    <div id="flMapNote"></div>`;
  $$('#flDyn .ev-hb button').forEach(b => b.addEventListener('click', () => { const t = $(`#scMetro [data-v="${b.dataset.v}"], #scBus [data-v="${b.dataset.v}"]`); t && t.click(); }));
  live(`${s.name}, ${pl} riders: lose ${r.pct_loss.toFixed(1)} percent of 45-minute reach; ${pct(r.share_pop_losing_gt10pct)} of residents lose more than 10 percent.`);
  if (mapToo) { failLayers(!!first); }
}
function failLayers(refit) {
  clearMap();
  const s = SCN.find(x => x.id === ST.fail.scn), D = FD, dark = C.theme() === 'dark';
  const noteEl = $('#flMapNote'); const note = t => { if (noteEl) noteEl.innerHTML = t ? `<div class="card ev-card warn"><p class="ev-sub" style="margin:0;color:var(--text)">${t}</p></div>` : ''; };
  const bounds = [];
  // location emphasis
  if (s.metro) {
    const hl = ['==', ['get', 'route'], s.metro];
    addLyr({ id: 'ev-f-case', type: 'line', source: 'lines', filter: hl, layout: { 'line-cap': 'round' }, paint: { 'line-color': '#B91C1C', 'line-width': 14, 'line-opacity': .45 } });
    addLyr({ id: 'ev-f-line', type: 'line', source: 'lines', filter: hl, layout: { 'line-cap': 'round' }, paint: { 'line-color': '#ef4444', 'line-width': 5, 'line-dasharray': [1.2, 1.2] } });
  } else {
    const loc = s.corr ? D.meta[s.corr] : D.meta.downtown, r = s.corr ? 500 : 600;
    if (loc) {
      addSrc('ev-f-ring', { type: 'Feature', geometry: circlePoly(loc.lon, loc.lat, r), properties: {} });
      addLyr({ id: 'ev-f-ringf', type: 'fill', source: 'ev-f-ring', paint: { 'fill-color': '#ef4444', 'fill-opacity': .18 } });
      addLyr({ id: 'ev-f-ringl', type: 'line', source: 'ev-f-ring', paint: { 'line-color': '#ef4444', 'line-width': 2, 'line-dasharray': [2, 1.5] } });
      const el = document.createElement('div'); el.className = 'ev-pin'; el.title = loc.name || s.name; marker(el, [loc.lon, loc.lat]);
      bounds.push([loc.lon, loc.lat]);
    }
  }
  // origin cells
  const cells = D.cells;
  if (cells && cells.features) {
    const has = cells.features.some(f => isNum(f.properties[s.key]));
    const feats = cells.features.map(f => ({ type: 'Feature', geometry: f.geometry, properties: { v: isNum(f.properties[s.key]) ? f.properties[s.key] : null, pop: f.properties.pop } }));
    addSrc('ev-cells', { type: 'FeatureCollection', features: feats });
    const vs = feats.map(f => f.properties.v).filter(v => v > 0).sort((a, b) => a - b), hi = vs.length ? Math.max(vs[Math.floor(vs.length * .95)], 1) : 1;
    addLyr({ id: 'ev-cells-base', type: 'circle', source: 'ev-cells', paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, 1.4, 12, 2.4], 'circle-color': dark ? '#97a1b0' : '#6a6457', 'circle-opacity': .35 } });
    if (has) {
      addLyr({ id: 'ev-cells-loss', type: 'circle', source: 'ev-cells', filter: ['>', ['coalesce', ['get', 'v'], 0], 0], layout: { 'circle-sort-key': ['get', 'v'] }, paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, ['interpolate', ['linear'], ['get', 'v'], 0, 2.4, hi, 5.5], 12, ['interpolate', ['linear'], ['get', 'v'], 0, 4, hi, 9]], 'circle-color': rampExpr(['get', 'v'], 0, hi), 'circle-opacity': .88, 'circle-stroke-width': .6, 'circle-stroke-color': outlineCol() } });
      onMap('mousemove', 'ev-cells-loss', e => { const p = e.features[0].properties; map.getCanvas().style.cursor = 'pointer'; popup(e.lngLat, `<div class="ev-pop"><b>Origin cell</b><div class="s">${num(p.pop)} residents</div><dl><dt>Reach lost</dt><dd>${num(p.v)}k people</dd></dl></div>`); });
      onMap('mouseleave', 'ev-cells-loss', () => { map.getCanvas().style.cursor = ''; popup(null); });
      note(`<span class="eyebrow" style="display:block;margin-bottom:6px">Map: reach lost per origin cell</span><div class="ev-ramp"></div><div class="ev-ramp-l"><span>none</span><span>${num(hi / 2)}k</span><span>${num(hi)}k+ people</span></div><span class="ev-note" style="display:block">Each dot is a 45-minute origin cell; colour is the thousand people it can no longer reach. Grey dots are unaffected. Red marks where the failure is.</span>`);
    } else note('The per-cell map for this scenario is not available yet. The percentages above are unaffected.');
    cells.features.forEach(f => bounds.push(f.geometry.coordinates));
  } else note('Origin-cell map is not available yet. The percentages above are unaffected.');
  if (refit) {
    const pts = bounds.filter(b => typeof b[0] === 'number');
    if (pts.length > 1) { const b = [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1])), Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))]; fit(b, 11.5); }
  }
}

/* ====================================================================== */
/* VIEW 4: spatial scan                                                    */
/* ====================================================================== */
function hatch(color) {
  const n = 12, d = new Uint8ClampedArray(n * n * 4), c = document.createElement('canvas').getContext('2d'); c.fillStyle = color; const hex = c.fillStyle; // normalised #rrggbb
  const r = parseInt(hex.slice(1, 3), 16), g = parseInt(hex.slice(3, 5), 16), b = parseInt(hex.slice(5, 7), 16);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const on = ((x + y) % n) < 2.2 || ((x + y) % n) > n - .1; const i = (y * n + x) * 4; if (on) { d[i] = r; d[i + 1] = g; d[i + 2] = b; d[i + 3] = 200; } }
  return { width: n, height: n, data: d };
}
const centroidOf = f => { const r = f.geometry.coordinates[0]; let x = 0, y = 0; r.forEach(p => { x += p[0]; y += p[1]; }); return [x / r.length, y / r.length]; };
let SC = null;
async function showScan(tok) {
  const G = await load('scan_clusters.geojson'); if (tok !== token) return;
  if (!G || !G.features) { body().innerHTML = unavailable('Are transit deserts real?', ['scan_clusters.geojson']); return; }
  SC = G;
  const by = m => G.features.filter(f => f.properties.method === m).sort((a, b) => a.properties.rank - b.properties.rank);
  const A = by('sampled20'), Cn = by('centroid');
  const sigA = A.filter(f => f.properties.p_perm <= .05).length, poisA = A.filter(f => f.properties.p_poisson <= .05).length;
  body().innerHTML = `<div class="ev-view"><h2 class="ev-h">Are transit deserts real?</h2>
    <p class="ev-lede">A spatial scan looks for circles with more unserved residents than chance would give. <strong>A permutation test</strong> re-shuffles the data and keeps its over-dispersion; <strong>the Poisson null</strong> ignores it, is anti-conservative, and calls every cluster significant.</p>
    <div class="ev-kpis" role="group" aria-label="Scan results">
      ${kpi(sigA + ' of ' + A.length, 'Survive permutation', 'clusters with p ≤ 0.05')}
      ${kpi(poisA + ' of ' + A.length, 'Pass Poisson', 'every one: too lenient')}
    </div>
    <div class="card ev-card"><div class="ev-card-h"><h3>Clusters on the map</h3></div>
      <div class="eyebrow" id="scanML">Method</div>
      <div class="ev-seg" role="radiogroup" aria-labelledby="scanML" id="scanM">${radioBtns([['sampled20', 'Sampled', '20 points'], ['centroid', 'Centroid', 'one point'], ['both', 'Compare', 'both']], ST.scan.method)}</div>
      <div class="ev-key" style="margin-top:10px"><span><svg width="26" height="14" aria-hidden="true"><rect x="1" y="1" width="24" height="12" rx="3" fill="var(--ev-sig)" opacity=".5" stroke="var(--ev-sig)" stroke-width="1.5"/></svg>Significant (p ≤ 0.05)</span><span><svg width="26" height="14" aria-hidden="true"><defs><pattern id="ph" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="var(--ev-sig)" stroke-width="2"/></pattern></defs><rect x="1" y="1" width="24" height="12" rx="3" fill="url(#ph)" stroke="var(--ev-sig)" stroke-width="1.5" stroke-dasharray="3 2"/></svg>Hatched: not significant</span><span id="scanAlt" hidden><svg width="26" height="14" aria-hidden="true"><rect x="1" y="1" width="24" height="12" rx="7" fill="none" stroke="var(--ev-blue)" stroke-width="2" stroke-dasharray="4 3"/></svg>Centroid method</span></div>
      <ol class="ev-list" id="scanList"></ol>
      <p class="ev-note" id="scanAgree"></p></div>
    <div class="card ev-card warn"><div class="ev-card-h"><h3>How to read the p-values</h3></div><p class="ev-sub" style="margin:0;color:var(--text)">The permutation p-value comes from re-shuffling unserved status across hexagons; 0.002 is the smallest value it can report here. Cluster 8 is borderline, and clusters 9 and up are plausible chance patterns.</p></div></div>`;
  radio($('#scanM'), v => { ST.scan.method = v; scanDraw(A, Cn, true); });
  scanDraw(A, Cn, false);
}
function scanDraw(A, Cn, refit) {
  clearMap();
  const m = ST.scan.method, prim = m === 'centroid' ? Cn : A, sel = m === 'both' ? A.concat(Cn) : prim;
  const dark = C.theme() === 'dark';
  $('#scanAlt').hidden = m !== 'both';
  $('#scanList').innerHTML = prim.map((f, i) => { const p = f.properties, sig = p.p_perm <= .05; return `<li><button type="button" class="ev-item ${sig ? '' : 'ns'}" data-i="${i}" aria-label="Cluster ${p.rank}, ${esc(p.near)}, ${sig ? 'significant' : 'not significant'}. Show on map."><div class="t"><span class="rk">${p.rank}</span><span class="nm">${esc(p.near)}</span><span class="ev-pill ${sig ? 'y' : 'n'}">${sig ? 'significant' : 'not significant'}</span></div><div class="m"><span>RR <b>${p.rel_risk.toFixed(1)}×</b></span><span>pop <b>${short(p.pop)}</b></span><span>unserved <b>${pct(p.share)}</b></span><span>perm. p <b>${p.p_perm < .01 ? p.p_perm.toFixed(3) : p.p_perm.toFixed(2)}</b></span><span>Poisson p <b>${p.p_poisson.toFixed(3)}</b></span></div></button></li>`; }).join('');
  const agree = () => { const sa = new Set(A.filter(f => f.properties.p_perm <= .05).map(f => f.properties.near)), sc = Cn.filter(f => f.properties.p_perm <= .05).map(f => f.properties.near); return sc.filter(n => sa.has(n)).length; };
  $('#scanAgree').innerHTML = m === 'both' || m === 'centroid' ? `Both methods flag the same places: ${agree()} of ${Cn.filter(f => f.properties.p_perm <= .05).length} significant centroid clusters are also significant when sampled (blue dashed = centroid method).` : 'RR = relative risk of being unserved inside the circle versus outside. Tap a cluster to zoom to it.';
  $$('#scanList button').forEach(b => b.addEventListener('click', () => { const f = prim[+b.dataset.i], c = centroidOf(f); fit(bboxOf([f]), 12); popup(c, scanPop(f.properties)); }));
  // map
  const fc = fs => ({ type: 'FeatureCollection', features: fs.map(f => ({ ...f, properties: { ...f.properties, sig: f.properties.p_perm <= .05 } })) });
  const col = C.css('--ev-sig'), alt = C.css('--ev-blue');
  const shown = m === 'both' ? A : prim;
  addSrc('ev-scan', fc(shown));
  map.addImage('ev-hatch', hatch(col)); own.images.push('ev-hatch');
  addLyr({ id: 'ev-scan-sig', type: 'fill', source: 'ev-scan', filter: ['==', ['get', 'sig'], true], paint: { 'fill-color': col, 'fill-opacity': dark ? .38 : .34 } }, underLines());
  addLyr({ id: 'ev-scan-ns', type: 'fill', source: 'ev-scan', filter: ['==', ['get', 'sig'], false], paint: { 'fill-pattern': 'ev-hatch', 'fill-opacity': dark ? .75 : .65 } }, underLines());
  addLyr({ id: 'ev-scan-sigl', type: 'line', source: 'ev-scan', filter: ['==', ['get', 'sig'], true], paint: { 'line-color': col, 'line-width': 2 } });
  addLyr({ id: 'ev-scan-nsl', type: 'line', source: 'ev-scan', filter: ['==', ['get', 'sig'], false], paint: { 'line-color': col, 'line-width': 1.6, 'line-dasharray': [2, 1.5] } });
  if (m === 'both') {
    addSrc('ev-scan-c', fc(Cn));
    addLyr({ id: 'ev-scan-cl', type: 'line', source: 'ev-scan-c', paint: { 'line-color': alt, 'line-width': 2, 'line-dasharray': [3, 2] } });
  }
  shown.forEach(f => { const el = document.createElement('div'); el.className = 'ev-mk' + (f.properties.p_perm <= .05 ? '' : ' ns'); el.textContent = f.properties.rank; marker(el, centroidOf(f)); });
  const hit = e => { const fs = map.queryRenderedFeatures(e.point, { layers: ['ev-scan-sig', 'ev-scan-ns'] }); return fs[0]; };
  const show = e => { const f = hit(e); map.getCanvas().style.cursor = f ? 'pointer' : ''; f ? popup(e.lngLat, scanPop(f.properties)) : popup(null); };
  onMap('mousemove', null, show); onMap('click', null, show);
  VIEWS.find(v => v.id === 'scan').map = () => scanDraw(A, Cn, false);
  fit(bboxOf(sel), 11);
}
function scanPop(p) { return `<div class="ev-pop"><b>#${p.rank} ${esc(p.near)}</b><div class="s">${p.method === 'centroid' ? 'Centroid method' : 'Sampled-20 method'}, radius ${p.radius_km} km</div><dl><dt>Relative risk</dt><dd>${(+p.rel_risk).toFixed(1)}×</dd><dt>Population</dt><dd>${short(p.pop)}</dd><dt>Unserved</dt><dd>${short(p.unserved)} (${pct(p.share)})</dd><dt>p permutation</dt><dd>${p.p_perm}</dd><dt>p Poisson</dt><dd>${p.p_poisson}</dd></dl></div>`; }

/* ====================================================================== */
/* VIEW 5: population units                                                */
/* ====================================================================== */
async function showUnits(tok) {
  const U = await load('popunits_compare.json'); if (tok !== token) return;
  if (!U || !U.sources) { body().innerHTML = pending('Population units', 'popunits_compare.json', 'Coverage depends on how residents are counted. This view will compare the WorldPop grid with functional population units: how much of the population lives within 400 m and 800 m of a stop under each, and which districts change most.'); return; }
  const S0 = U.sources, cols = ['var(--accent)', 'var(--ev-blue)', 'var(--ev-purple)'];
  let html = `<div class="ev-view"><h2 class="ev-h">Population units</h2><p class="ev-lede">Does the answer to "who is served?" depend on how we count people? Same network, different population surfaces.</p>`;
  html += `<div class="card ev-card"><div class="ev-card-h"><h3>Share of residents near a stop</h3></div>${S0.map((s, i) => `<div class="ev-grp"><div class="eyebrow">${esc(s.name)}</div><div class="ev-sub">${num(s.total_pop)} people${s.n_units != null ? ' in ' + num(s.n_units) + ' units' : ''}</div>${hbars([{ label: 'Within 400 m', v: s.pct_400, text: s.pct_400.toFixed(0) + '%', color: cols[i % 3] }, { label: 'Within 800 m', v: s.pct_800, text: s.pct_800.toFixed(0) + '%', color: cols[i % 3] }], { max: 100 })}</div>`).join('')}</div>`;
  if (U.districts && U.districts.length && S0.length > 1) {
    const rows = U.districts.map(d => ({ ...d, dl: d.pct800_b - d.pct800_a })).sort((a, b) => Math.abs(b.dl) - Math.abs(a.dl));
    const tr = d => `<tr><td>${esc(d.name)}</td><td>${short(d.pop_a)} / ${short(d.pop_b)}</td><td>${d.pct800_a.toFixed(0)} / ${d.pct800_b.toFixed(0)}%</td><td class="${d.dl > 0 ? 'pos' : 'neg'}">${sgn(d.dl)}</td></tr>`;
    html += `<div class="card ev-card"><div class="ev-card-h"><h3>Where the two disagree</h3></div><div class="ev-sub">A = ${esc(S0[0].name)}; B = ${esc(S0[S0.length - 1].name)}. Change in share within 800 m, in percentage points.</div>
      <table class="ev-table"><thead><tr><th scope="col">District</th><th scope="col">Pop A / B</th><th scope="col">800 m A / B</th><th scope="col">&Delta; pp</th></tr></thead><tbody>${rows.slice(0, 10).map(tr).join('')}</tbody></table>
      ${rows.length > 10 ? `<details class="ev-data"><summary>Show all ${rows.length} districts</summary><table class="ev-table"><tbody>${rows.slice(10).map(tr).join('')}</tbody></table></details>` : ''}</div>`;
  }
  if (U.note) html += `<div class="card ev-card warn"><p class="ev-sub" style="margin:0;color:var(--text)">${esc(U.note)}</p></div>`;
  body().innerHTML = html + '</div>';
  live('Population unit comparison loaded.');
  VIEWS.find(v => v.id === 'units').map = null;
}

/* ====================================================================== */
/* VIEW 6: heat (shared Landsat surface-temperature product; see src/heat_exposure.py) */
/* ====================================================================== */
let heatData = null, heatToggle = false, HD = null;
const degC = (v, d = 1) => isNum(v) ? v.toFixed(d) + ' °C' : 'n/a';
function lstLegend() {
  const o = heatData && heatData.overlay; if (!o) return '';
  const r = o.ramp, lo = r[0][0], hi = r[r.length - 1][0], pos = t => ((t - lo) / (hi - lo) * 100).toFixed(1);
  return `<div class="hx-ramp" style="background:linear-gradient(90deg,${r.map(([t, c]) => `${c} ${pos(t)}%`).join(',')})"></div>
    <div class="hx-ticks" aria-hidden="true">${r.filter((_, i) => i % 2 === 0).map(([t]) => `<span style="left:${pos(t)}%">${t}°</span>`).join('')}</div>
    <p class="ev-note">Land <strong>surface</strong> temperature in °C: Landsat 8/9, median of cloud-free summer scenes 2021-2025, at about 10:30. Not air temperature and not what a person feels; afternoon surfaces are hotter. Accuracy about ±2 °C, ${o.px_m} m pixels. Blue is water, crops and trees; the desert edge is as hot as the built city.</p>`;
}
const rasterWanted = () => !!(heatData && heatData.overlay) && (heatToggle || (C.S.tab === 'evidence' && cur === 'heat' && ST.heat.layer === 'lst'));
function heatLayer() {
  if (!map) return;
  const on = rasterWanted(), has = !!map.getLayer('hx-lst');
  if (!on) { if (has) map.removeLayer('hx-lst'); if (map.getSource('hx-lst')) map.removeSource('hx-lst'); return; }
  if (!has) {
    const o = heatData.overlay;
    if (!map.getSource('hx-lst')) map.addSource('hx-lst', { type: 'image', url: o.url, coordinates: o.coordinates });
    map.addLayer({ id: 'hx-lst', type: 'raster', source: 'hx-lst', paint: { 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, map.getLayer('desert-fill') ? 'desert-fill' : underLines());
  }
  map.setPaintProperty('hx-lst', 'raster-opacity', C.theme() === 'dark' ? .66 : .74);
}
function scatterSvg(pts, xl, yl, c) {
  const W = 340, H = 236, ml = 38, mr = 12, mt = 12, mb = 36;
  const xs = pts.map(p => p.x), ys = pts.map(p => p.y), x0 = Math.min(0, Math.floor(Math.min(...xs) / 10) * 10), x1 = Math.ceil(Math.max(...xs) / 10) * 10 || 1, y0 = Math.floor(Math.min(...ys)), y1 = Math.ceil(Math.max(...ys));
  const x = v => ml + (v - x0) / (x1 - x0 || 1) * (W - ml - mr), y = v => mt + (y1 - v) / (y1 - y0 || 1) * (H - mt - mb);
  const xt = [0, .25, .5, .75, 1].map(f => x0 + (x1 - x0) * f), yt = []; for (let v = y0; v <= y1 + 1e-9; v += (y1 - y0) > 6 ? 2 : 1) yt.push(v);
  const byX = pts.slice().sort((a, b) => b.x - a.x), byY = pts.slice().sort((a, b) => b.y - a.y), lab = new Set([byX[0], byX[1], byY[0], byY[byY.length - 1]]);
  return `<svg class="ev-chart hx-sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(yl)} against ${esc(xl)} for ${pts.length} districts. Spearman rho ${c.rho}, 95% interval ${c.lo} to ${c.hi}.">
    ${yt.map(v => `<line class="gl" x1="${ml}" x2="${W - mr}" y1="${y(v)}" y2="${y(v)}"/><text class="ax" x="${ml - 6}" y="${y(v) + 3.5}" text-anchor="end">${v}°</text>`).join('')}
    ${xt.map(v => `<text class="ax" x="${x(v)}" y="${H - mb + 14}" text-anchor="middle">${Math.round(v)}</text>`).join('')}
    ${pts.map(p => `<circle class="pt" cx="${x(p.x).toFixed(1)}" cy="${y(p.y).toFixed(1)}" r="${(3 + Math.sqrt(p.pop / 1e6) * 4).toFixed(1)}"><title>${esc(p.name)}: ${p.x.toFixed(0)} / ${p.y.toFixed(1)} °C</title></circle>`).join('')}
    ${[...lab].map(p => { const r = x(p.x) > W - 90; return `<text class="val" x="${(x(p.x) + (r ? -7 : 7)).toFixed(1)}" y="${(y(p.y) + 3.5).toFixed(1)}" text-anchor="${r ? 'end' : 'start'}">${esc(p.name)}</text>`; }).join('')}
    <text x="${(ml + W - mr) / 2}" y="${H - 5}" text-anchor="middle">${esc(xl)}</text></svg>`;
}
const HXV = {
  cov: { k: 'home_lst_vs_no_stop_800', x: d => 100 - d.pct_800m, y: d => d.home_lst, xl: 'Residents with no stop within 800 m (%)', yl: 'Surface temperature where residents live' },
  gap: { k: 'walk_lst_vs_gap', x: d => d.gap_min, y: d => d.walk_lst, xl: 'Transit slower than car (median minutes)', yl: 'Surface temperature along access walks' }
};
const r2 = v => v.toFixed(2).replace('-', MINUS);
const rhoTxt = c => c && c.rho != null ? `ρ = ${r2(c.rho)} (95% CI ${r2(c.lo)} to ${r2(c.hi)}), ${c.n} districts` : 'n/a';
function heatScatter() {
  const v = HXV[ST.heat.xvar], c = HD.corr[v.k];
  const pts = HD.districts.filter(d => d.in_corr && isNum(v.x(d)) && isNum(v.y(d))).map(d => ({ name: d.name, pop: d.pop, x: v.x(d), y: v.y(d) }));
  $('#hxScatter').innerHTML = `<div class="ev-sub">${esc(v.yl)} (°C). Dot size = residents.</div>${scatterSvg(pts, v.xl, v.yl, c)}<p class="ev-note" style="margin-top:2px">Spearman rank correlation <strong>${rhoTxt(c)}</strong></p>`;
}
function heatLegendHtml() {
  const m = ST.heat.layer;
  if (m === 'lst') return lstLegend();
  if (m === 'stops') return `<div class="ev-ramp"></div><div class="ev-ramp-l"><span>low priority</span><span>hot, unshaded and busy</span></div><p class="ev-note">Each dot is a physical stop (stops within 150 m merged). Ringed dots are the 25 highest scores. Hover or tap for the numbers.</p>`;
  return `<div class="ev-ramp"></div><div class="ev-ramp-l"><span>43°</span><span>45°</span><span>47°+</span></div><div class="ev-nodata"><i></i>Too few residents near a stop</div><p class="ev-note">Mean surface temperature along residents' walks to their nearest stop, by district. The whole range is about 4 °C, twice the satellite's stated error.</p>`;
}
function heatMap(refit) {
  clearMap(); heatLayer();
  const m = ST.heat.layer, dark = C.theme() === 'dark';
  if (m === 'stops') {
    const st = HD.stops, hi = st[0].heat_score;
    addSrc('evs-hx', { type: 'FeatureCollection', features: st.map(s => ({ type: 'Feature', properties: { ...s }, geometry: { type: 'Point', coordinates: [s.lon, s.lat] } })) });
    addLyr({ id: 'evl-hx', type: 'circle', source: 'evs-hx', layout: { 'circle-sort-key': ['get', 'heat_score'] }, paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 9, ['case', ['<=', ['get', 'rank'], 25], 5, 2.2], 13, ['case', ['<=', ['get', 'rank'], 25], 11, 6]], 'circle-color': rampExpr(['get', 'heat_score'], 5, hi), 'circle-opacity': .9, 'circle-stroke-width': ['case', ['<=', ['get', 'rank'], 25], 2, .6], 'circle-stroke-color': ['case', ['<=', ['get', 'rank'], 25], dark ? '#ffffff' : '#14110c', outlineCol()] } });
    onMap('mousemove', 'evl-hx', e => { map.getCanvas().style.cursor = 'pointer'; popup(e.lngLat, stopPop(e.features[e.features.length - 1].properties)); });
    onMap('mouseleave', 'evl-hx', () => { map.getCanvas().style.cursor = ''; popup(null); });
    onMap('click', 'evl-hx', e => popup(e.lngLat, stopPop(e.features[e.features.length - 1].properties)));
  } else if (m === 'dist' && HD.geo) {
    addSrc('evs-hxd', HD.geo);
    addLyr({ id: 'evl-hxd', type: 'fill', source: 'evs-hxd', paint: { 'fill-color': ['case', ['==', ['typeof', ['get', 'walk_lst']], 'number'], rampExpr(['get', 'walk_lst'], 43, 47), dark ? '#3a4352' : '#b9b3a6'], 'fill-opacity': dark ? .7 : .72 } }, underLines());
    addLyr({ id: 'evl-hxd-o', type: 'line', source: 'evs-hxd', paint: { 'line-color': outlineCol(), 'line-width': .8, 'line-opacity': .7 } }, underLines());
    const pop = e => { const p = e.features[0].properties, n = k => (p[k] == null || p[k] === 'null') ? null : +p[k]; popup(e.lngLat, `<div class="ev-pop"><b>${esc(p.name)}</b><dl><dt>Along access walks</dt><dd>${degC(n('walk_lst'))}</dd><dt>Where residents live</dt><dd>${degC(n('home_lst'))}</dd><dt>Access walk</dt><dd>${isNum(n('walk_min')) ? n('walk_min').toFixed(1) + ' min' : 'n/a'}</dd><dt>No stop within 800 m</dt><dd>${isNum(n('pct_800m')) ? (100 - n('pct_800m')).toFixed(0) + '%' : 'n/a'}</dd><dt>Car gap</dt><dd>${isNum(n('gap_min')) ? n('gap_min').toFixed(0) + ' min' : 'too few trips'}</dd></dl></div>`); };
    onMap('mousemove', 'evl-hxd', e => { map.getCanvas().style.cursor = 'pointer'; pop(e); });
    onMap('mouseleave', 'evl-hxd', () => { map.getCanvas().style.cursor = ''; popup(null); });
    onMap('click', 'evl-hxd', pop);
  }
  if (refit) fit([31.05, 29.88, 31.52, 30.2], 12);
}
function stopPop(p) {
  return `<div class="ev-pop"><b>#${p.rank} ${esc(p.name)}</b><div class="s">shade priority ${(+p.heat_score).toFixed(0)} of 100</div><dl><dt>Surface at stop</dt><dd>${degC(+p.lst)}</dd><dt>Modelled shade, 15:00</dt><dd>${Math.round(+p.shade * 100)}%</dd><dt>Routes</dt><dd>${p.routes}</dd><dt>Vehicles / h</dt><dd>${num(+p.tph)}</dd><dt>Residents nearest</dt><dd>${short(+p.pop)}</dd></dl></div>`;
}
async function showHeat(tok) {
  const [Hd, geo] = await Promise.all([load('heat.json'), load('heat_districts.geojson')]); if (tok !== token) return;
  if (!Hd || !Hd.stops || !Hd.summary) { body().innerHTML = pending('Heat exposure', 'heat.json', 'Walking to a stop in a Cairo summer is a health risk, not just a delay. This view needs the heat-exposure export (run <code>src/heat_exposure.py</code>).'); return; }
  heatData = HD = Hd; HD.geo = geo;
  const s = Hd.summary, f = Hd.stops_facts, c = Hd.corr, top = Hd.stops.slice(0, 12), b45 = s.share_above_45c_if_lst_pm2c, rr = Hd.reroute;
  let html = `<div class="ev-view"><h2 class="ev-h">Heat exposure</h2><p class="ev-lede">How hot is the ground people cross to reach a stop, where would shade reach the most riders, and are the worst-served districts also the hottest? Satellite <strong>surface</strong> temperature along the walks of <strong>${short(s.pop_with_access_walk)} residents</strong> to their nearest stop.</p>
    <div class="kpis">
      ${kpi(`${s.walk_lst_mean_c.toFixed(1)}<small>°C</small>`, 'Surface along the walk', `80% of walks: ${s.walk_lst_p10_c} to ${s.walk_lst_p90_c} °C`, 'satellite accuracy about ±2 °C', 'hero')}
      ${kpi(`${Math.round(s.share_walk_time_above_45c * 100)}<small>%</small>`, 'Of walk time above 45 °C', 'surface, at about 10:30', `${Math.round(b45[0] * 100)}% to ${Math.round(b45[1] * 100)}% if the satellite reads 2 °C high or low`)}
      ${kpi(`${Math.round(s.shade_15h_mean * 100)}<small>%</small>`, 'Of the walk in shade', 'modelled at 15:00 in July', 'buildings and tree cover; heights biased low')}
      ${kpi(`${s.walk_min_median}<small>min</small>`, 'Median access walk', `${Math.round(s.share_with_stop_800m_street * 100)}% have a stop within 800 m by street`, `9 in 10 walk under ${s.walk_min_p90} min`)}
    </div>
    <div class="card ev-card"><div class="ev-card-h"><h3>On the map</h3></div>
      <div class="ev-seg" role="radiogroup" aria-label="Heat map layer" id="hxLayer">${radioBtns([['lst', 'Surface', 'temperature'], ['stops', 'Stops', 'shade priority'], ['dist', 'Districts', 'walk heat']], ST.heat.layer)}</div>
      <div id="hxLegend">${heatLegendHtml()}</div></div>
    <div class="card ev-card"><div class="ev-card-h"><h3>Where shade would reach the most riders</h3></div>
      <p class="ev-sub">Priority = hot, unshaded stop × busy stop (routes, scheduled vehicles per hour, residents whose nearest stop it is). There are no ridership counts, so "busy" is a proxy. ${num(f.n_clusters)} physical stops ranked.</p>
      <ol class="ev-list">${top.map((t, i) => `<li><button type="button" class="ev-item${t.p_top >= .8 ? '' : ' ns'}" data-i="${i}"><div class="t"><span class="rk">${i + 1}</span><span class="nm">${esc(t.name)}</span></div><div class="m"><span>surface <b>${degC(t.lst)}</b></span><span>shade <b>${Math.round(t.shade * 100)}%</b></span><span><b>${t.routes}</b> routes</span><span><b>${num(t.tph)}</b> veh/h</span><span>top 25 in <b>${Math.round(t.p_top * 100)}%</b> of error draws</span></div></button></li>`).join('')}</ol>
      <p class="ev-note">A shortlist, not an order. Stops differ little (80% sit between ${f.lst_at_stops_p10_c} and ${f.lst_at_stops_p90_c} °C), so with 1 °C of local satellite error and the shade model's height bias only ${f.top_k_stable} of the top ${f.top_k} stay there in 80% of draws (filled badge). ${Math.round(f.share_clusters_no_modelled_shade * 100)}% of stops have under 5% modelled shade. Busy stops are not hotter than quiet ones (${rhoTxt(f.rho_busy_vs_lst).replace('districts', 'stops')}).</p></div>
    <div class="card ev-card"><div class="ev-card-h"><h3>Do the worst-served districts have the hottest walks?</h3></div>
      <div class="ev-big"><b>No</b><span>no reliable link in either direction</span></div>
      <div class="ev-seg" role="radiogroup" aria-label="Compare heat with" id="hxX">${radioBtns([['cov', 'Coverage', 'no stop in 800 m'], ['gap', 'Car gap', 'transit vs car']], ST.heat.xvar)}</div>
      <div id="hxScatter"></div>
      <table class="ev-table hx-corr"><thead><tr><th scope="col">District-level pair</th><th scope="col">ρ</th><th scope="col">95% CI</th><th scope="col">n</th></tr></thead><tbody>
        ${[['home_lst_vs_no_stop_800', 'Home surface temp. vs no stop in 800 m'], ['walk_lst_vs_gap', 'Walk surface temp. vs car gap'], ['home_lst_vs_unreach', 'Home surface temp. vs no transit path'], ['crop_vs_no_stop_800', 'Cropland share vs no stop in 800 m'], ['walk_min_vs_gap', 'Walk minutes vs car gap'], ['dose_vs_gap', 'Heat dose (°C-min) vs car gap']].map(([k, l]) => { const r = c[k], sig = r.lo > 0 || r.hi < 0; return `<tr class="${sig ? 'base' : ''}"><td>${l}</td><td>${sgn(r.rho, 2)}</td><td>${sgn(r.lo, 2)} to ${sgn(r.hi, 2)}</td><td>${r.n}</td></tr>`; }).join('')}</tbody></table>
      <p class="ev-note">The least-covered districts are farm districts on the Delta fringe (Qanatir, Auseem, Badrashain, Tukh), and irrigated land is the coolest surface in the region, so poor coverage and hot ground do not coincide. Where transit loses most to the car, walks are <strong>longer</strong>, not hotter: heat dose rises with the gap only because walk minutes do. Intervals are bootstraps over districts; highlighted rows exclude zero.</p></div>
    <div class="card ev-card"><div class="ev-card-h"><h3>Shade, not rerouting</h3></div>
      <div class="ev-big"><b>${(rr.mean_reduction * 100).toFixed(1)}%</b><span>mean exposure cut from taking the coolest walking route</span></div>
      <p class="ev-note">The heat team compared fastest and coolest walking routes on ${rr.n} feeder walks: median saving ${(rr.median_reduction * 100).toFixed(1)}%, 9 in 10 under ${(rr.p90_reduction * 100).toFixed(0)}%. Streets are uniformly hot at this resolution, so the router does not offer a "cool route". The lever is shade at stops and on their approaches.</p></div>
    <details class="ev-data card ev-card"><summary>All ${Hd.districts.length} districts</summary><table class="ev-table"><thead><tr><th scope="col">District</th><th scope="col">Home °C</th><th scope="col">Walk °C</th><th scope="col">Walk min</th><th scope="col">No stop</th></tr></thead><tbody>${Hd.districts.slice().sort((a, b) => b.home_lst - a.home_lst).map(d => `<tr><td>${esc(d.name)}</td><td>${d.home_lst.toFixed(1)}</td><td>${isNum(d.walk_lst) ? d.walk_lst.toFixed(1) : MINUS}</td><td>${isNum(d.walk_min) ? d.walk_min.toFixed(1) : MINUS}</td><td>${isNum(d.pct_800m) ? Math.round(100 - d.pct_800m) + '%' : MINUS}</td></tr>`).join('')}</tbody></table></details>
    <div class="card ev-card warn"><p class="ev-sub" style="margin:0;color:var(--text)">${esc(Hd.note)}</p></div></div>`;
  body().innerHTML = html;
  live('Heat exposure loaded.');
  heatScatter(); heatMap(true);
  VIEWS.find(v => v.id === 'heat').map = () => heatMap(false);
  radio($('#hxLayer'), v => { ST.heat.layer = v; $('#hxLegend').innerHTML = heatLegendHtml(); heatMap(false); });
  radio($('#hxX'), v => { ST.heat.xvar = v; heatScatter(); });
  $$('#evBody .ev-item').forEach(b => b.addEventListener('click', () => {
    const t = top[+b.dataset.i];
    if (ST.heat.layer !== 'stops') { ST.heat.layer = 'stops'; $$('#hxLayer button').forEach(x => { const on = x.dataset.v === 'stops'; x.setAttribute('aria-checked', on); x.tabIndex = on ? 0 : -1; }); $('#hxLegend').innerHTML = heatLegendHtml(); heatMap(false); }
    map.flyTo({ center: [t.lon, t.lat], zoom: 14.5, padding: pad(), duration: C.REDUCED ? 0 : 900 }); popup([t.lon, t.lat], stopPop(t)); if (C.MOBILE()) C.setSheet('half');
  }));
}

/* ====================================================================== */
/* shell: sub-navigation, routing, hooks                                   */
/* ====================================================================== */
const SHOW = { gap: showGap, tod: showTod, fail: showFail, scan: showScan, units: showUnits, heat: showHeat };
function buildNav() {
  const nav = $('#evNav');
  nav.innerHTML = VIEWS.map(v => `<button type="button" role="tab" id="evt-${v.id}" data-v="${v.id}" aria-selected="false" tabindex="-1" aria-controls="evBody">${esc(v.label)}<small>${esc(v.sub)}</small></button>`).join('');
  const bs = $$('button', nav);
  bs.forEach((b, i) => {
    b.addEventListener('click', () => setView(b.dataset.v));
    b.addEventListener('keydown', e => {
      const k = e.key, d = k === 'ArrowRight' ? 1 : k === 'ArrowLeft' ? -1 : k === 'ArrowDown' ? 3 : k === 'ArrowUp' ? -3 : k === 'Home' ? -99 : k === 'End' ? 99 : 0;
      if (!d) return; e.preventDefault();
      const n = Math.abs(d) === 99 ? (d < 0 ? 0 : bs.length - 1) : (i + d + bs.length) % bs.length; bs[n].focus(); bs[n].click();
    });
  });
}
function setView(id) {
  if (!SHOW[id] || !map) return;
  const tok = ++token; cur = id;
  $$('#evNav button').forEach(b => { const on = b.dataset.v === id; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
  body().setAttribute('aria-labelledby', 'evt-' + id);
  clearMap(); popup(null);
  body().innerHTML = '<div class="ev-skel" aria-hidden="true"><i></i><i></i><i></i></div>';
  const sc = $('#body'); if (sc) sc.scrollTop = 0;
  try { history.replaceState(null, '', location.pathname + location.search + '#evidence/' + id); } catch (e) {}
  const v = VIEWS.find(x => x.id === id); v.map = null;
  Promise.resolve(SHOW[id](tok)).catch(err => { console.error(err); if (tok === token) body().innerHTML = unavailable(v.title, ['see console']); });
}
function onTab(id) {
  if (!map) return;
  if (id === 'evidence') { setView(cur || 'gap'); }
  else { token++; clearMap(); if (/^#evidence/.test(location.hash)) try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {} }
}
function openFromHash() {
  const m = /^#evidence(?:\/(\w+))?/.exec(location.hash); if (!m) return false;
  const id = SHOW[m[1]] ? m[1] : (cur || 'gap'); cur = id;
  C.selectTab('evidence');
  if (C.MOBILE() && C.S.sheet === 'peek') C.setSheet('half');
  return true;
}
/* surface-temperature overlay toggle in the Map layers tab */
async function addHeatToggle() {
  const host = $('#toggles'); if (!host || $('#tg-heat')) return;
  heatData = await load('heat.json'); const ok = !!(heatData && heatData.overlay);
  const row = document.createElement('div'); row.className = 'tg'; row.id = 'tg-heat'; if (!ok) row.setAttribute('aria-disabled', 'true');
  row.innerHTML = `<span class="sw" style="background:linear-gradient(90deg,#7fcdbb,#fecc5c,#e31a1c)"></span><div class="lab"><b id="lb-heat">Surface temperature</b><small>${ok ? 'Landsat summer daytime, not air temperature' : 'Not available: run src/heat_exposure.py'}</small></div><span class="switch-hit"><button class="switch" role="switch" id="sw-heat" aria-labelledby="lb-heat" aria-checked="false" ${ok ? '' : 'disabled'}></button></span>`;
  host.appendChild(row);
  if (!ok) return;
  const lg = document.createElement('div'); lg.className = 'card'; lg.id = 'heatLegend'; lg.hidden = true; lg.innerHTML = `<div class="eyebrow">Surface temperature</div>${lstLegend()}`;
  $('#pane-layers').appendChild(lg);
  $('#sw-heat').addEventListener('click', e => { heatToggle = !heatToggle; e.currentTarget.setAttribute('aria-checked', heatToggle); lg.hidden = !heatToggle; heatLayer(); });
}
function init() {
  C = window.CMM; map = C.map;
  buildNav();
  document.addEventListener('cmm:tab', e => onTab(e.detail));
  document.addEventListener('cmm:theme', () => {
    if (C.S.tab === 'evidence' && cur) { const v = VIEWS.find(x => x.id === cur); if (v && v.map) { clearMap(); v.map(); } }
    else heatLayer();
  });
  $$('[data-open-evidence]').forEach(b => b.addEventListener('click', () => { C.selectTab('evidence'); if (C.MOBILE() && C.S.sheet === 'peek') C.setSheet('half'); }));
  addEventListener('hashchange', openFromHash);
  addHeatToggle();
  openFromHash();
}
if (window.CMM) init(); else document.addEventListener('cmm:ready', init, { once: true });
})();
