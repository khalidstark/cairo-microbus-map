# Method

Pipeline (run in order, all from the repo root with `.venv`): `scripts/fetch_osm.py`, `scripts/fetch_metro_names.py`, `src/popgrid.py`, `src/build_feed.py`, `scripts/tomtom_corridors.py`, `src/calibrate.py`, `src/build_feed.py` again (applies the factors), `src/access.py`, `src/netmetrics.py`, `src/accessibility_gap.py`, `src/analysis.py`, `src/or_models.py`, `tests/gen_parity.py` + `node tests/parity.js`, `scripts/validate_r5.py` (needs r5py and `scripts/clip_pbf.py`).

## 1. Network and feed
TfC feed cleaned (see DATA_QUALITY.md), metro L1-L3 added from OSM with times from TfC's measured metro speed (37.2 km/h, 25 s dwell). Metro headways are an **assumption**: 3 min in peaks (07-10, 15-19), 5 min otherwise; TfC's 2016 nominal 104-162 s was judged optimistic. Everything is expressed as GTFS `frequencies.txt` (headway-based), the same representation Digital Matatus uses for informal service. Output: `data/processed/cairo_multimodal_gtfs.zip` (validated, 0 errors).

## 2. Frequency / headway estimation: what we did and did not do
We did **not** estimate headways ourselves: no GPS or boarding data exist. We inherit TfC's single headway per route direction (median 39 min, mean 56 min, range 1 to 417 min; 14-seat orange microbuses median ~21 min, CTA buses ~80 min) and only (a) floor values under 60 s, (b) flag those above 2 h. A defensible refresh method (Digital Matatus style) is to collect timestamped GPS from 5-10 vehicles per route and fit headway = service span / observed departures per window; not done here.
Waiting time in the router is headway/2, capped at 30 min. For fill-and-go microbuses (no timetable) this is a reasonable average, but a rider at a busy terminal may wait less and one at an unpopular stop far more.

## 3. TomTom calibration (and a negative ML result)
* 88 bus patterns sampled by agency (orange 40, CTA 20, CTA minibus 12, coop 8, 8-seat 6, MM 3; length 6-35 km), first / middle / last stop as waypoints, 5 departure times on Sunday 2026-12-06, 440 requests, car travel time with historical traffic.
* Median TomTom travel time relative to 03:00: 08:00 x1.09, 13:00 x1.09, 17:30 x1.25, 21:00 x1.05. Median car speed 37 km/h at night, 34 at 08:00, 30 at 17:30.
* TfC time profile relative to midday (median over all 1,090 patterns): 06:30 0.78, 08:00 0.88, 09:00 0.94, 17:00 1.07, 21:00 1.07 (monotone "gets slower through the day"). Disagrees with TomTom around the morning peak.
* **Calibration rule**: scale TfC run times in each window by factor = TomTom profile interpolated at the window midpoint / TfC median profile (factors 1.26 at 06:30, 1.13 at 08:00, 1.03 at 13:00, 1.05 at 17:00, 0.95 at 19:00, 0.89 at 21:00). Applied to buses only. The *level* of TfC bus times is not changed (it is 1.65 x car time, correlation 0.67, plausible for stopping vehicles; no way to verify).
* **ML tried**: gradient boosting to predict the route-level 17:30/03:00 congestion ratio from agency, length, stops, location, headway, detour; GroupKFold(5) by 0.1-degree cell. Result: MAE 0.151 vs 0.111 for predicting the mean; R2 = -0.41. With 88 samples and weak features, **the model is worse than the baseline and was not used**. Congestion factors are applied as city-wide window medians, not per-route.

## 4. Routing and its validation
See `docs/OR_MODEL.md` section 0. Additional external check against **Conveyal R5 via r5py** (the reference engine; uses the same feed and an OSM street network clipped from Geofabrik): 120 random OD pairs between populated cells, Sunday 08:00 with a 30-minute window, median of R5's Monte Carlo; `data/processed/r5_validation.csv`.
* Reachable in R5: 104/120, in ours: 55/120. The difference is policy: R5 walks as far as needed, we cap access/egress at 800 m straight-line (x1.3). That cap is a real limitation (and a feature when talking about deserts).
* On the 55 pairs reachable in both: correlation 0.87, median difference +0.8 min (ours minus R5), median absolute relative error 10%, 60% within 10 minutes, mean absolute error 9.7 min, extremes -29 / +36 min. We therefore claim "same order of accuracy as the reference on this model", not agreement to the minute: differences come from walking on streets vs straight lines, R5's randomised frequency boarding vs our expected wait, and R5 allowing more transfers.

## 5. Spatial analysis
* Population: WorldPop 100 m summed to 500 m cells (16,003 cells, 21.31 M). Distances are straight-line to the nearest stop (projected metres, cos(30.05 deg) scaling); 400 m and 800 m buffers.
* Access score (0-100) = 50% proximity (linear 0-800 m) + 50% frequency (departures per hour at stops within 400 m, 60/h = full score). Desert score = 100 - access. Choices are judgement calls and listed here for transparency.
* 45-minute reach: RAPTOR one-to-all at 08:00 from the 5,056 cells with >= 800 residents; destinations = cells whose nearest stop is reached with walking time included; unit is population (jobs unavailable, see DATA_SOURCES.md). Population-weighted mean 1.5 M reachable; median origin 0 because 5.7 M residents are beyond 800 m of a stop.
* Districts from geoBoundaries ADM2; only districts >= 20k residents reported.
* Graph metrics (`data/processed/netmetrics.json`): 1,202 stop clusters at 150 m; route graph (routes linked if they share a cluster) has 1 component (605 routes), density 0.18, mean 107 transfer options per route (inflated by mega-hubs such as Abd Al Moneim Riad with 109 routes).
* Step-free service: `data/processed/accessibility_gap.json`.
* Proposed feeders: DBSCAN (eps ~1.3 km) over cells with no stop within 800 m and >= 1,000 residents, centroid joined to the nearest hub (>= 30 routes) or metro station if within 12 km. Rider estimates assume 1 daily transit trip per resident and a 25% capture (both **assumptions**), vehicles = riders / 168 (14 seats x 12 loaded trips).

## 6. Limitations to state in the video
Straight-line walking; 2019 survey; headways not observed; no jobs data; fare model assumed; metro headways assumed; metro L3 incomplete in OSM; desert = no *mapped* service; single-day TomTom prediction; no transfer penalty in the search.
