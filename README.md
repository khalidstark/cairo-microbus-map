# Cairo Microbus Map

Greater Cairo (about 21 M people in our study box) moves mostly on informal microbuses and minibuses. Route planners show the metro and almost nothing else, so riders learn routes by word of mouth, planners cannot see where service is missing, and nobody can combine microbus, metro and walking into one trip with a fare. This project turns the Transport for Cairo survey of that network into a validated multimodal GTFS feed, a Digital-Matatus-style line map and a journey planner (microbus, bus, metro, walking, with fares) that runs in the browser, and then measures how the mapped network performs: who lives near a stop, and how transit compares with driving for 4,500 real surveyed trips. It also includes operations-research models and a business case. GIW26 Cross-Faculty Geospatial Hackathon, Track 1 (urban mobility).

![Journey planner: Giza Square to City Stars at 08:00, fastest option 78 min, 4 rides, about 43 EGP (microbus legs estimated)](docs/img/journey-desktop.jpg)

| | |
|---|---|
| ![3D view](docs/img/view3d-desktop.jpg) | ![Evidence: transit vs car gap](docs/img/evidence-gap-desktop.jpg) |
| **3D view.** Buildings, routes stacked above the city, stop columns, the chosen journey as a raised path. The vehicles are simulated from each route's 2019 headway; they are not live positions. | **Evidence > Car gap.** Districts coloured by how many minutes transit is slower than the car for surveyed trips. |
| ![Evidence: heat exposure](docs/img/evidence-heat-desktop.jpg) | <img src="docs/img/journey-mobile.png" alt="Mobile layout" width="260"> |
| **Evidence > Heat.** Landsat summer surface temperature (about 10:30; not air or felt temperature) and the walk to the nearest stop. | **Mobile.** The same journey with the panel as a bottom sheet. |

## Key results

All numbers are from `docs/` and `data/processed/`. "Mapped" means present in the 2018-19 survey; a missing stop can be a survey gap as well as a service gap.

| Question | Result |
|---|---|
| Network in the merged feed | 605 routes, 2,311 stops, 9,818 trips (TfC: 602 routes, 2,222 stops; plus metro lines 1-3 from OSM, 89 stations). MobilityData validator: 0 errors |
| Residents near a mapped stop | 48% within 400 m (95% band 41-55%), 73% within 800 m (64-81%), straight-line. 5.7 M people have no mapped stop within 800 m. By street distance only 63% have a stop within 800 m |
| Transit vs car, 4,500 surveyed trips | 15.3% have no transit path at all. Where a path exists the car is faster for 99.9% of trips; median transit 56 min vs car 20 min; median gap 35.4 min (95% CI 34.5-36.3), ratio 2.8x |
| Transfers | 82% of routable trips need at least one transfer, 51% two or more; median fare 24 EGP (microbus part modelled) |
| Does the gap survive optimistic assumptions | Zero waiting: car still faster for 99.1%, gap 20.6 min. Zero waiting and the car at the slow end of its 90% interval: 91% |
| Price of fast access | Median 0.54 EGP per minute saved (95% CI 0.48-0.60), 497 car/taxi/tuk-tuk/motorcycle trips; taxi 0.67 at the official meter tariff (2.04 at ride-hailing app prices), tuk-tuk 0.59, motorcycle 0.56. Tuk-tuk, motorcycle and car costs are assumptions |
| Time of day | TomTom puts the congestion peak at 17-18 h (x1.24 vs free flow at 18:00), not 08:00. The TfC time profile is uncorrelated with it. Moving to the hourly model changes median door-to-door time by about 0 min |
| Are the transit deserts statistically real | 9 of 12 spatial-scan clusters are significant under a permutation null (all 12 under the weaker Poisson null) |
| Disruption | Metro line 1 or 2 down: -34% to -39% of 45-minute reach for step-free riders vs -13% for everyone. Blocking a top bus corridor costs the network under 2.5% |
| Step-free service | 13 of 602 routes carry any wheelchair flag. Counting the metro as step-free, 18% of residents are within 400 m of step-free service (37% within 800 m) |
| Stop siting (MILP) | 150 new stops cover 2.18 M more people, proved optimal, vs 0.27 M for random siting. The optimum equals greedy here |
| Heat | Surface temperature along access walks averages 44.6 C; 24% of the walk is in modelled shade. The worst-served districts are not the hottest (Spearman -0.21, 95% CI -0.50 to 0.10) |
| Router speed | 3-17 ms per query in the browser |

Negative and weak results, stated plainly:

- An ML model to predict route congestion failed cross-validation (R2 = -0.41, worse than predicting the mean) and was not used.
- The hourly travel-time model beats the older 5-point profile by only 0.35 points of MAPE, and it is validated against TomTom on held-out corridors, not against bus times.
- The 35-minute gap is modelled, not measured. Transit times come from 2019 run times, one headway per route and expected waits. The real gap is likely smaller; the zero-wait bound is 21 min.
- The share of walk time above 45 C is 20%, but 4% to 49% if the satellite reads 2 C high or low, so it is not a robust number. The shade shortlist is a shortlist, not an order (4 of the top 25 stops stay in the top 25 in 80% of 400 draws).
- The route-rationalisation and frequency-allocation gains (below) rest on derived fleet numbers and are upper bounds, not savings forecasts.
- Nothing here shows that riders would switch mode or that anyone would pay for the product.

## Data sources

Full table with URLs, row counts and what could not be obtained: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md). Fixes and caveats: [docs/DATA_QUALITY.md](docs/DATA_QUALITY.md). Fetched 2026-11-29 unless noted.

| Source | What it is | Licence / date |
|---|---|---|
| Transport for Cairo GCR GTFS (World Bank sponsored) | 602 routes, 2,222 stops, 9,810 trips; the core microbus / minibus / bus network | CC BY 4.0; survey 2018-19, feed dated 2019-07-29 |
| TfC Metro GTFS | Used only to measure metro speed (37.2 km/h) and dwell (25 s); not redistributed | CC BY-NC 4.0; 2016 |
| OpenStreetMap (Overpass, Geofabrik) | Metro lines 1-3 with both line 3 services (89 stations), pedestrian graph (1.7 M nodes), roads, steps | ODbL |
| WorldPop Egypt 100 m | Population; 21.31 M people in the study box | CC BY 4.0; 2020 |
| geoBoundaries Egypt ADM2 | District boundaries | CC BY 3.0 IGO; 2020 |
| TfC origin-destination survey | 22,220 trip lines; 13,311 in the study box, 4,500 routed for the gap analysis | CC BY-NC 4.0; 2021-2024 |
| TfC population / employment hexagons | 1,525 H3 hexagons (CAPMAS 2018), used for the spatial scan | CC BY-NC 4.0 |
| TomTom Routing and Flow APIs | Historic-traffic car travel times for a Sunday (2026-12-06, a working day in Egypt); only derived factors are committed | TomTom developer terms, free tier |
| Shared functional population units | 7,276 units, CAPMAS-2018 controlled, from `_shared_data/population` | CC BY-NC derived |
| Shared heat product | Landsat 8/9 surface temperature, median of 179 summer scenes 2021-2025 at about 10:30, 30 m; modelled shade | Landsat (USGS) |
| GlobalBuildingAtlas LoD1 (TUM) | Building tiles for the 3D view; display only | not committed |
| Official fare decisions and metro operating plan, as reported with dates | Metro tiers (27 Mar 2026), CTA bus and minibus fares, Giza and Cairo microbus line fares, white-taxi tariff (10 Mar 2026), metro trips per day (Feb 2026) | News reports of government decisions; URLs and dates in DATA_SOURCES.md; read 2026-11-30 |

What is modelled, assumed or simulated (the full list with reasons is at the end of [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md)):

- **The network is the 2018-19 survey.** The calendar is re-dated to 2026-27, which assumes the survey still describes service seven years later. The network has changed since. The OD trips are from 2021-24.
- **Headways are not observed.** TfC gives one headway per route direction for the whole day (median 39 min). We inherit it. The time-of-day control changes run times, not frequencies. Waiting is headway / 2, capped at 30 min.
- **Metro headways are derived, not timetabled**: service span divided by the official trips per day (line 1 4.7 min, line 2 3.8 min, line 3 9.9 min on each of its two services), constant all day. The even split of line 3 between its two services is an assumption.
- **Fares are part official, part modelled.** Metro tickets, the CTA bus fare (13 EGP) and the CTA-licensed minibus fare (19 EGP) are the official 2026 fares. **Microbus fares are modelled**: clamp(4.5 + 0.6 x km ridden, 8, 20.5) EGP, a line fitted to official March 2026 line fares on nine matched routes (mean error 0.8 EGP, worst 2.5). Governorates set one fare per line; what a rider pays for part of a line is not published.
- **Car times are TomTom predictions for a future Sunday**, not observed speeds. For the gap analysis 520 trips were sent to TomTom and a log-log model extends them to the rest (5-fold CV MAPE 17.7%, 90% interval +/-43% for a single trip).
- **Bus run times** are TfC levels scaled by a car-congestion profile. There are no GPS or boarding records for Cairo microbuses.
- **The 3D vehicles are simulated** from headways and run times. They are not live positions; no vehicle tracking exists.
- **Costs behind the price of fast access**: the taxi cost is the official meter tariff (two reports of it disagree; see GAP_ANALYSIS.md). Tuk-tuk, motorcycle and car running costs are assumptions: no tariff exists.
- **Proposed feeder lines and their rider and vehicle estimates** are a clustering heuristic with assumed demand (one trip per resident per day, 25% captured). They are not designed routes.
- **Shade is modelled** (building heights biased low, plus tree cover). The heat layer is surface temperature in the morning, not thermal comfort.
- **60 TomTom-to-OSM matches were hand-labelled** by the analyst from rendered overlays, not checked in the field.
- **Business figures** (prices, contract counts, refresh budget, market shares) are our assumptions, tagged [A] in BUSINESS_MODEL.md.
- No jobs data, no ridership counts, no Arabic stop names in the source (0 of 2,222).

## Method in brief

Depth is in [docs/METHOD.md](docs/METHOD.md), [docs/OR_MODEL.md](docs/OR_MODEL.md), [docs/GAP_ANALYSIS.md](docs/GAP_ANALYSIS.md) and [docs/TIME_OF_DAY.md](docs/TIME_OF_DAY.md).

1. **Feed.** The TfC feed is cleaned (1,685 impossible stop-to-stop legs re-timed, 60 s headway floor, calendar re-dated), the metro is added from OSM, and everything is written as a headway-based GTFS. Fixes are logged in `data/processed/fixes.json`.
2. **Router.** Our own frequency-based RAPTOR, in Python (`src/router.py`) and as a JavaScript twin in the browser (`web/router.js`). It returns fastest, fewest-transfers and cheapest journeys with fares, up to 4 boardings. Walks to and from stops are capped at 800 m, measured as straight line x 1.3. The cheapest option is a Pareto-by-round approximation, not an exact bicriteria search.
3. **Router validation.** Python vs JavaScript: 60 random pairs, 0 mismatches. Against Dijkstra on a time-dependent graph: identical on 84.4% of 32 pairs at 4 boardings, 96.9% at 8. Against Conveyal R5 on 120 pairs: 56 reachable in both (R5 reaches 104 because it walks further than our 800 m cap); on those, correlation 0.88, median absolute relative error 9%. We claim the same order of accuracy as the reference, not agreement to the minute.
4. **Time of day.** TomTom historic-traffic times on 44 bus corridors for every hour (792 cached calls) feed a CoarseETA-style model (hour x corridor percentile). Leave-corridor-out MAPE 4.35% vs 9.8% for free flow only.
5. **Transit-vs-car gap** (the Kigali method). Each surveyed trip is routed at its survey hour with street-network walking (every stop within 1,500 m), then compared with a car time. Sensitivity runs cover 1, 3 or 5 candidate stops, transfer penalties and zero waiting. Allowing 3 candidate stops cuts the transfer share only from 91% to 82% (Kigali: 79% to 43%), so Cairo's transfers come from route structure.
6. **Spatial analysis.** Population within 400 / 800 m, a transit-desert score, 45-minute reach from 5,056 origin cells, a Kulldorff spatial scan with a permutation null, disruption tests, and a bootstrap band on coverage. Repeating the coverage analysis on the functional population units leaves the conclusions unchanged (48.4% vs 48.3% within 400 m; district ranks correlate 0.97).
7. **Operations research** (HiGHS through `scipy`, no commercial solver). Max-coverage stop siting as a MILP (gap 0.0%, about 10 s). Route rationalisation as a set-multicover MILP, 10-16% below a greedy baseline; read it as evidence of overlapping service (37% of patterns have a near-duplicate), not as a savings forecast. Square-root-rule frequency allocation: demand-weighted mean wait 28.9 to 11.0 min at the same fleet, an upper bound. A gap-weighted siting variant shares 132 of 150 sites with the plain one.
8. **Machine learning.** Gradient boosting for route congestion was tried and rejected (see above). A three-class model for the TomTom-OSM join reaches 73% CV accuracy on 60 labels, which is indicative only; headline times do not use the join.
9. **Heat.** Surface temperature and shade are integrated along each resident's walk to the nearest stop (`src/heat_exposure.py`). Choosing the coolest walking route saves a mean 1.3% of exposure, so the router offers no cool route; shade at busy, hot stops is the lever.

## Business model and verdict

Detail, sources and tags (sourced / assumed / unverified): [docs/BUSINESS_MODEL.md](docs/BUSINESS_MODEL.md). Pitch and storyboard: [docs/PITCH.md](docs/PITCH.md).

- **Who could pay.** Government and planning bodies (governorates, Transport for Cairo, CTA) for a transit-desert and competitiveness diagnostic with an annual refresh; donors that already finance Cairo transport; second, an API or refresh retainer for navigation and ride-hailing apps. Payments and advertising are options, not the plan.
- **Size.** Year-3 revenue of about USD 0.1-0.5 M per year. This is an assumption, not market evidence. A data-refresh floor of about USD 17k per year is also our own estimate.
- **Verdict: not a business on its own.** The money is in the fares, not in the map. The comparable open-data projects (Digital Matatus, Trufi) were grant funded. The numbers support a lean team, not venture returns.
- **What would kill it.** No institutional owner for updates; unclear rights to the 2019 data; Google or Moovit building the same coverage for free, as happened in Nairobi; driver hostility if the tool is seen as surveillance.
- **What is untested.** Nobody was asked to pay. The survey records trips made, not choices, so mode switch and willingness to pay are unknown. The next step is three buyer conversations.

## How to run

### Web app

```
ln -s /Users/khalid/projects/_shared_data/tiles/buildings web/tiles3d   # once, for 3D buildings (see below)
cd web && python3 -m http.server 8765
```

Open http://localhost:8765. The app is static; routing runs in the browser (`web/router.js`). Useful links:

- `?demo=0` Giza Square to City Stars, `?demo=1` Helwan to Heliopolis
- `?view=3d` 3D mode, add `&orbit=1` for a rotating camera
- `#evidence/gap`, `#evidence/heat` open an Evidence view directly

**3D mode** (the `3D` button, or `?view=3d`): extruded buildings, routes stacked above the city, stops as columns sized by routes served, vehicles simulated from each route's headway for the chosen hour, and the chosen journey as an arch. The building tiles (150 MB, GlobalBuildingAtlas, z12-14) are shared between projects and **not committed**. `web/tiles3d` is a git-ignored symlink to `/Users/khalid/projects/_shared_data/tiles/buildings`; create it once with the `ln -s` line above. Without the link 3D still works, only without buildings. deck.gl 9.0.38 is vendored in `web/vendor/` and loaded on first use of 3D.

### Pipeline

Raw data (about 370 MB) is not committed; the scripts below re-create it. The TomTom key is read from a local `.env` and never stored. Processed outputs are committed, so the app runs without the pipeline.

```
python3 -m venv .venv
.venv/bin/pip install pandas numpy geopandas shapely pyproj pyarrow requests gtfs-kit scikit-learn scipy matplotlib networkx rasterio
```

Then, from the repo root, in this order (from `docs/METHOD.md`):

```
.venv/bin/python scripts/fetch_osm.py
.venv/bin/python scripts/fetch_metro_names.py
.venv/bin/python src/popgrid.py
.venv/bin/python src/build_feed.py
.venv/bin/python scripts/tomtom_corridors.py
.venv/bin/python src/calibrate.py
.venv/bin/python src/build_feed.py          # again, applies the calibration factors
.venv/bin/python src/access.py
.venv/bin/python src/netmetrics.py
.venv/bin/python src/accessibility_gap.py
.venv/bin/python src/export_lines.py        # line map for the app
.venv/bin/python src/analysis.py
.venv/bin/python src/or_models.py
.venv/bin/python scripts/fare_check.py       # modelled microbus fare vs official line fares
.venv/bin/python scripts/validate_r5.py     # needs r5py and scripts/clip_pbf.py
```

The second-pass evidence layers (hourly model, gap analysis, scan, disruption, population units, heat, web export) follow; their order is in `docs/METHOD.md` section 7. After `src/tod_model.py`, copy `data/processed/network_hourly.json` to `web/data/network.json` and run the router parity test on it: `.venv/bin/python tests/gen_parity.py data/processed/network_hourly.json && node tests/parity.js`. The gap analysis reads the OD survey from the sibling `cairo-microbus-feeder` project, and the heat and population-unit steps read `/Users/khalid/projects/_shared_data`.

## Repo layout

| Path | What |
|---|---|
| `web/` | MapLibre app (line map, click-to-route, time toggle, desert layer, insights, 3D mode in `view3d.js`); `web/screenshots/` holds older captures |
| `web/analysis.js` | Evidence tab: transit-vs-car gap, time of day, disruption, scan significance, population units, heat exposure (`src/heat_exposure.py`) |
| `data/processed/cairo_multimodal_gtfs.zip` | Validated merged GTFS (605 routes, 2,311 stops) |
| `data/processed/*.json, *.csv` | Calibration, OR results, district table, R5 validation |
| `data/processed/gap/` | Gap-analysis summary, per-trip table, district and OD GeoJSON |
| `src/` | Feed build, router (`router.py`), analysis, OR models |
| `scripts/` | Data fetchers (OSM, TomTom, R5 cross-check), `fare_check.py` (modelled fare vs official line fares) |
| `tests/` | Python/JS router parity test |
| `docs/` | GAP_ANALYSIS, TIME_OF_DAY, PITCH, METHOD, OR_MODEL, BUSINESS_MODEL, DATA_SOURCES, DATA_QUALITY, REFERENCES; `docs/img/` README images |

## Limitations

- The feed is a 2018-19 survey re-dated to 2026; coverage is biased to central and inner Cairo (TfC's own statement). Nine districts have zero mapped stops. "No service" on the map can mean "not surveyed".
- One headway per route all day, not observed. No GPS, boardings or vehicle counts exist in open form for Cairo.
- Transit times in the gap analysis are modelled. Do not quote 35 minutes as a measurement.
- The OD sample is unweighted, and the survey hour is the interview time used as a departure-hour proxy.
- Three distance rules are in use, on purpose. The **planner** in the app allows a walk of up to 800 m to or from a stop, measured as straight line x 1.3 (so about 615 m in a straight line), and 400 m for a transfer; it allows 4 boardings and has no transfer penalty. The **gap analysis** walks on the street network to stops within 1,500 m. The **coverage** figures (48% / 73%) use plain straight-line distance to the nearest stop.
- Microbus fares are modelled, metro headways are derived from trip counts, and tuk-tuk, motorcycle and car costs in the price of fast access are assumptions.
- Metro run times use one speed and dwell measured on line 1 in a 2016 feed. The LRT and the East Nile monorail are in the OSM download but not in the network.
- Step-free quality cannot be assessed at stop level: OSM has 2,915 steps ways and only 27 kerb or elevator points in the Cairo extract. Metro accessibility is asserted by the 2016 feed and unverified.
- TomTom data is a single predicted day for cars, not buses.
- Population is an estimate (WorldPop 2020 and CAPMAS 2018 correlate 0.83 per hexagon). There is no jobs layer.
- The business numbers are guesses to be replaced by buyer quotes.

## Data credits and licences

- Contains data created by Transport for Cairo (TfC) under the "Public Transit in the GCR - Mapping Central and Inner Cairo" project sponsored by the World Bank (CC BY 4.0).
- **The TfC origin-destination survey (2021-24) and the TfC population / employment hexagons are CC BY-NC 4.0: non-commercial use only.** A derived per-trip table with rounded values is committed. A commercial product built on them needs a licence from TfC. The 2016 TfC metro feed is also CC BY-NC; it is used only to measure speed and dwell.
- OpenStreetMap contributors (ODbL), via Overpass and Geofabrik.
- WorldPop (CC BY 4.0). geoBoundaries (CC BY 3.0 IGO).
- TomTom Routing API (developer terms; raw responses are not committed).
- Landsat 8/9 surface temperature through the shared heat product. GlobalBuildingAtlas (TUM) building tiles, heights estimated. Basemap tiles: Esri, HERE, Garmin, OpenStreetMap contributors.
- Literature and method references: [docs/REFERENCES.md](docs/REFERENCES.md).
