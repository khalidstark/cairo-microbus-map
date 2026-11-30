# Data sources (all fetched 2026-11-29 unless noted; real data only, nothing synthetic)

Raw files live in `data/raw/` (git-ignored, about 370 MB). Re-create with the scripts named below. Processed outputs in `data/processed/` and `web/data/` are committed (about 24 MB).

| # | Dataset | URL | Licence | Rows / size | Used for |
|---|---|---|---|---|---|
| 1 | Transport for Cairo, GCR GTFS `20190729_GTFS_CTA-Paratransit` (feed v1.29072019, survey 2018-19, World Bank sponsored) | https://github.com/transportforcairo/GCR-Transit-Data (commit 2020-03-26) | CC BY 4.0, attribution: "This data was created by Transport for Cairo 'TfC' under the 'Public Transit in the GCR - Mapping Central and Inner Cairo' project sponsored by the World Bank." | 7 agencies, 602 routes, 1,090 shapes (181,718 points), 2,222 stops, 9,810 trips, 222,804 stop_times, 9,810 frequencies | Core microbus / minibus / bus network |
| 2 | Transport for Cairo Metro GTFS (2016, v0.5) | https://github.com/transportforcairo/Metro-GTFS | **CC BY-NC 4.0** | 3 routes, 188 stops, 128 stop_times | Only to measure metro speed (37.2 km/h) and dwell (25 s). Stops/trips not redistributed. |
| 3 | OSM metro route relations and station nodes (L1 rel. 421705, L2 421706, L3 17625746) | Overpass API (overpass-api.de, kumi.systems mirror; `scripts/fetch_osm.py`, `scripts/fetch_metro_names.py`) | ODbL | 21 route relations in bbox (3 metro lines x 2 dirs, LRT, monorail, intercity rail, 1 bus), 83 metro stops used | Metro lines/stations in the feed |
| 4 | OSM public-transport stop nodes (bus_stop, platforms, stations) | Overpass | ODbL | 3,249 nodes | Context only, not merged (TfC stops are the survey) |
| 5 | OSM primary..tertiary roads | Overpass | ODbL | 22,769 ways (24 MB) | Context (not used in router) |
| 6 | WorldPop Egypt 2020 population 100 m (UN-adjusted not applied) | https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/EGY/egy_ppp_2020.tif | CC BY 4.0 | 127 MB raster; 21.31 M people inside lon 30.9-31.9, lat 29.7-30.3; 16,003 cells of 500 m with pop > 0.5 | Demand / population |
| 7 | geoBoundaries Egypt ADM2 (OCHA ROMENA/HDX + CAPMAS, 2020) | https://www.geoboundaries.org/api/current/gbOpen/EGY/ADM2/ | CC BY 3.0 IGO | 365 units, 82 intersect the study area, 70 with >= 20k residents | District statistics |
| 8 | OSM admin boundaries (levels 4) | Overpass | ODbL | 8 governorates (levels 6-8 returned 0 features, hence #7) | Not used |
| 9 | TomTom Routing API, calculateRoute with `traffic=true`, `departAt` 2026-12-06 (Sunday) 03:00, 08:00, 13:00, 17:30, 21:00 (+02:00) | https://api.tomtom.com/routing/1/ (key read at runtime from a local .env, never stored or printed) | TomTom developer terms, free tier; raw responses cached in `data/raw/tomtom/` (not committed), only derived factors committed | 88 sampled bus patterns x 5 times = 440 requests (`scripts/tomtom_corridors.py`) | Time-of-day congestion factors and a sanity check of TfC run times |
| 10 | Geofabrik Egypt extract | https://download.geofabrik.de/africa/egypt-latest.osm.pbf | ODbL | 179 MB, clipped to bbox with `scripts/clip_pbf.py` | Street network for the R5 cross-check |
| 11 | MobilityData GTFS validator v8.0.1 (tool) | https://github.com/MobilityData/gtfs-validator | Apache-2.0 | n/a | Validation |

## Fares (sourced anchors + assumption)
* Giza Square to end of Pyramids/Faisal line: 9.5 EGP, Giza governorate schedule March 2026, reported by Youm7 (https://www.youm7.com/7335065), fetched via search snippet only.
* Giza regular minibus 14 -> 16 EGP, April 2025 (same search result). Cairo/Giza/Qalyubia fares +10-15% after the October 2025 fuel rise, "taking distance into account" (Governor Ibrahim Saber), no table found.
* Metro: Cairo governorate lists four tiers by stations travelled (<=9: 10 EGP, <=16: 12, <=23: 15, up to 39: 20) at https://cairo.gov.eg/en/governorate-services/transportation-services/metro/metro-tickets/ (page unreachable from this machine; figures from the search result summary; undated). Earlier 2024 tiers were 8/10/15/20.
* **Assumption**: microbus fare = clamp(3.5 + 0.7 x km, 5, 20) EGP, rounded to 0.5. This reproduces ~9.5 EGP at 8-9 km and is flagged everywhere it is shown. Cairo has no published per-km tariff that we could find, and fares are negotiated at the terminal by cooperatives.

## Requested but not obtained (be honest in the video)
* **Meta HRSL, Google Open Buildings v3, Microsoft footprints**: not downloaded (tile sizes vs the disk budget and time). WorldPop is the only population layer; no building-density cross-check.
* **OSM footpaths, crossings, kerbs, wheelchair tags, POIs (jobs proxy)**: queries are defined in `scripts/fetch_osm.py` but Overpass returned HTTP 429/504 repeatedly for these heavy queries in this session. Therefore the accessibility analysis uses the TfC `wheelchair_accessible` trip flags only, and the demand side has no jobs data (population only).
* **WhereIsMyTransport, Mapillary, other open Cairo transit datasets**: none verified to be openly downloadable; not used. Egyptian "Not Without My Bike" could not be identified.
* Real vehicle counts, boardings, GPS traces: none exist in open form for Cairo.


## Added in the second pass
| # | Dataset | Source | Licence | Use |
|---|---|---|---|---|
| 12 | TfC OD survey 2021-24, 22,220 trip lines (read-only from `cairo-microbus-feeder`) | https://data.transportforcairo.com/geoserver/ows (`geonode:trip_lines`) | CC BY-NC 4.0 | Transit-vs-car gap (13,311 trips in box; 4,500 routed). Derived per-trip table committed with rounded values; commercial reuse needs a TfC licence |
| 13 | TfC population/employment H3-8 hexagons (CAPMAS 2018, 1,525 hexagons) | same WFS | CC BY-NC 4.0 | Spatial scan regions, population-source sensitivity |
| 14 | TomTom Routing hourly (792 calls), free-flow (44), trip car times (520); Flow Segment Data zoom 14 (127) | api.tomtom.com, key from local .env (never stored), cached in `data/raw/tomtom2`, `tomtom_flow` | TomTom developer terms | Time-of-day model, car times, OSM join |
| 15 | OSM pedestrian graph (1.9 M edges) from the sibling last-mile project, read-only | Geofabrik | ODbL | Street-level access walking |
| 16 | OSM `highway=steps` (2,915 ways), kerb/elevator points (27) from the Cairo extract via pyogrio | Geofabrik | ODbL | Step-free evidence (too sparse for stop-level analysis) |
| 17 | Shared functional population units (VTG-Pop, 7,276 units, CAPMAS-2018 controlled) and hourly presence | `/Users/khalid/projects/_shared_data/population` (READY 2026-11-30 02:03) | CC BY-NC derived | Coverage / desert / scan / siting comparison vs WorldPop |
| 18 | Sibling cairo-traffic Flow log (Nov 28, 3 bridges) | `cairo-traffic/data/tomtom_log.csv` | TomTom terms | Consistency check only |
