# Data sources (fetched 2026-11-29 unless noted)

Every dataset below is a real, published source. Nothing in the tables is synthetic. Some things built on top of them are **modelled, assumed or simulated**, and they are listed in one place: the section "What is modelled, assumed or simulated" at the end of this file. Fares and metro service were re-sourced on 2026-11-30.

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

## Fares (re-sourced 2026-11-30; every page below was opened and read on that date)

| Fare | Value used | Status | Source |
|---|---|---|---|
| Metro, lines 1-3 | 10 EGP up to 9 stations, 12 up to 16, 15 up to 23, 20 for more than 23 (up to 39). One ticket covers changes between lines | **Official** | Ministry of Transport decision, in force from 27 Mar 2026. Masrawy, 27 Mar 2026: https://www.masrawy.com/news/news_egypt/details/2026/3/27/2963113 (the two lower tiers rose from 8 and 10 EGP; the 15 and 20 EGP tiers were unchanged). English report: Egyptian Streets, 27 Mar 2026, https://egyptianstreets.com/2026/03/27/egypt-raises-train-and-metro-ticket-prices-starting-today/ |
| CTA regular bus (agency `CTA`, 179 routes) | 13 EGP flat per boarding | **Official** | Cairo governorate decision of 10 Mar 2026 after the fuel-price rise (12 to 13 EGP; air-conditioned 23 to 25). Youm7, 12 Mar 2026: https://www.youm7.com/7336809. Since 15 Jul 2026 smart-card holders pay 5 / 8 / 13 EGP by stations travelled; cash riders still pay 13 (Al-Ain, 11 Jul 2026: https://al-ain.com/article/cairo-public-buses-new-ticket-system-july-2026). We use the cash fare; the feed does not say which CTA lines are air-conditioned |
| Minibus licensed by CTA (agency `CTA_M`, 59 routes) | 19 EGP flat per boarding | **Official fare, our mapping** | Same decision: mass-transit company minibus 18 to 19 EGP (air-conditioned 22 to 25), Youm7 link above. Mapping TfC's "Minibus licensed by CTA" to that fare class is our reading |
| Microbus, 8-seater, coop minibus, Mwasalat Misr (agencies `P_O_14`, `P_B_8`, `COOP`, `MM`; 364 routes) | clamp(4.5 + 0.6 x km ridden, 8, 20.5) EGP, rounded to 0.5 | **Modelled** | No per-km tariff exists: governorates set one fare per line. Giza list in force from 10 Mar 2026 (Youm7, 10 Mar 2026: https://www.youm7.com/7335065): 11 line fares from 7 to 20.5 EGP, among them Giza Square to the end of Haram or Faisal 9.5, Giza Square to Omraneyya 8, Imbaba to Tahrir 8, Bulaq Al Dakrur to Nahia 8, Marioteya to Maadi 16, Giza Square to 6th of October 19, Giza Square to Tagamoa 20.5. Cairo, same date (Shbabbek, 10 Mar 2026: https://shbabbek.com/show/267583): short lines inside a district 8 (was 7), medium lines 8.5 or 9, long connecting lines such as Abdel Moneim Riad to Faisal or 10th District to Ramses 11 to 13. Seven of these lines match nine surveyed TfC routes. The line 4.5 + 0.6 km is a least-squares fit through the six routes above the floor (fitted 4.46 + 0.61); the 8 EGP floor and 20.5 EGP cap are the official range. On full line length the mean absolute error is 0.78 EGP and the worst case is 10th District to Ramses, where the model gives 14.5 against an official 11 to 13 (`scripts/fare_check.py`, `data/processed/fare_anchors.json`). The fit is in-sample and small. Cairo governorate's own line-by-line table is posted at the terminals; no report we could open reproduces it. No Mwasalat Misr price list was found |

What stays assumed in the fare model: (1) what a rider pays for **part** of a microbus line. The tariff is per line; we charge for the distance ridden with an 8 EGP minimum. (2) One curve is used for Giza, Cairo and Qalyubia lines; it is fitted on seven Giza routes and two Cairo routes. (3) The GTFS `fare_attributes` carry one fare per route (the full-line fare); the planner charges by distance ridden.

Earlier values, for the record: before 2026-11-30 the model was clamp(3.5 + 0.7 km, 5, 20) for every bus and microbus, calibrated to two reported fares, and each metro line change was charged as a new ticket.

## Metro service (re-sourced 2026-11-30)
* **Trips per day**: line 1 488, line 2 610, line 3 461 (working days, Ministry of Transport operating plan for Ramadan 2026; first trains 05:15, last trains about 00:15, line 2 to 00:30-00:40). Egypt Telegraph, 13 Feb 2026: https://www.egypttelegraph.com/219847 ; Banker News, 15 Feb 2026: https://banker.news/126625. This is the only per-line count we found; a non-Ramadan report gives 1,508 trips per day for the three lines together (Akhbar El-Yom headline; the page itself blocks automated reading), 3% below the Ramadan total of 1,559.
* **Headway used** = service span / trips per direction: line 1 280 s (4.7 min), line 2 228 s (3.8 min), line 3 297 s on the shared trunk, i.e. 594 s (9.9 min) on each of its two services. Constant all day: no peak / off-peak split is published (the same plan mentions 4.5 min before iftar). **Assumption**: line 3 trips are split evenly between the Cairo University and Rod El-Farag Axis services. Before 2026-11-30 the feed assumed 3 min in peaks and 5 min otherwise on every line.
* **Line 3 northern branch** (Kit Kat to Rod El-Farag Axis: Sudan, Imbaba, Al-Bohy, Al-Kawmeiah, Ring Road, Rod El-Farag Axis) is OSM relation 2063304. It was in the downloaded OSM file all along; the first build used only relation 17625746 (to Cairo University). The feed now has both services and 89 stations.
* Metro run times still come from one speed (37.2 km/h) and one dwell (25 s) measured on line 1 of TfC's 2016 feed and applied to all lines: an **assumption** for lines 2 and 3.

## Taxi and other costs in the price of fast access (re-sourced 2026-11-30)
* **White taxi, official meter**: 15 EGP flag-fall including the first km, 4 EGP per further km, Cairo governorate tariff of March 2026. Masrawy, 3 Nov 2026: https://www.masrawy.com/news/news_economy/details/2026/11/3/3072996/ . Waiting charges are not in the article and are left out (lower bound). The same article reports that for a 7 km trip (39 EGP on the meter) apps quoted 74 (DiDi), 80 (Uber, InDrive) and 110 EGP (Careem) and a street taxi asked 120; we report a x2.05 sensitivity.
* **Petrol**: 92-octane 22.25 EGP per litre since 10 Mar 2026 (Shbabbek: https://shbabbek.com/show/267583), held by the pricing committee on 15 Oct 2026 (Banker News: https://banker.news/156346). Not used in a formula; given as context for the car running cost.
* **Tuk-tuk, motorcycle, private-car running cost**: no tariff or price list exists. They stay **assumed** (see GAP_ANALYSIS.md).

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

## What is modelled, assumed or simulated (audit of 2026-11-30)

Status words: **official** = a published decision or count with a dated source; **derived** = computed from official or surveyed figures by a stated rule; **modelled** = a fitted or rule-based estimate; **assumed** = a number we chose; **simulated** = generated for display. "Stays" gives the reason no real source could replace it.

| Input | Status | Value | Why it stays, or what replaced it |
|---|---|---|---|
| Routes, stops, run-time levels | Surveyed 2018-19 | TfC GTFS | Real but seven years old. No newer open survey exists; a field survey is out of scope |
| Service calendar | Assumed | Re-dated to 2026-11-01..2027-12-31 | The source calendar expired in 2021 |
| Bus and microbus headways | Surveyed 2018-19, one value per route direction | Median 39 min | No GPS, boarding or dispatch data exist in open form |
| Waiting time | Modelled | Headway / 2, at most 30 min | Standard expected wait; fill-and-go departures are not timetabled |
| Metro headways | Derived (was assumed 3 / 5 min) | 280 s, 228 s, 594 s per line 3 service | From official trips per day; see "Metro service" |
| Line 3 split between its two services | Assumed | Even | No per-service trip count found |
| Metro speed and dwell | Measured on line 1 (2016 feed), assumed for lines 2-3 | 37.2 km/h, 25 s | No current timetable is published in machine-readable form |
| Metro line 3 branch to Rod El-Farag Axis | Real (was missing) | 6 stations added | OSM relation 2063304 |
| LRT, East Nile monorail | Not included | | Present in the OSM download; outside the surveyed area for most of their length. Left out, stated in the README |
| Metro fares | Official (the 20 EGP tier was tagged unverified in one doc) | 10 / 12 / 15 / 20 EGP | See "Fares" |
| CTA bus, CTA-licensed minibus fares | Official (were modelled) | 13 EGP, 19 EGP | See "Fares" |
| Microbus, 8-seater, coop, Mwasalat Misr fares | Modelled | clamp(4.5 + 0.6 km, 8, 20.5) EGP | No per-km tariff exists; fitted to official line fares on 9 matched routes |
| Fare for part of a line | Assumed | By distance ridden, 8 EGP minimum | Stage fares are not published |
| Walking in the planner | Modelled | Straight line x 1.3 at 1.25 m/s; 800 m access, 400 m transfer | A street graph is too large for the browser. The gap analysis and heat layers use the OSM street network |
| Time-of-day run times | Modelled from TomTom | Hour x corridor-percentile multipliers | TomTom historic-traffic predictions for cars on a future Sunday (real API responses, 792 calls). No bus GPS exists |
| Car times for the gap analysis | TomTom for 520 trips, modelled for the rest | Log-log model, CV MAPE 17.7% | Free-tier quota; the model error is reported |
| Taxi cost | Official tariff as reported (was assumed) | 15 EGP + 4 EGP/km, waiting excluded | Two reports of the March 2026 tariff disagree (13.5 + 3 EGP/km in the other); the second is a sensitivity |
| Tuk-tuk, motorcycle, private-car running cost | Assumed | 0.55x / 0.45x a 2019 ride-hail card scaled x2.6; 3 EGP/km | Tuk-tuks are unlicensed and have no tariff; no price list found |
| Value of time | Assumed | 50% of hourly income from the survey income band | Convention, not measured |
| OD survey hour | Proxy | Interview time used as departure hour | The survey does not record departure time |
| 3D vehicles | Simulated | Count = run time / headway per route and hour | No vehicle positions exist; labelled in the app |
| Proposed feeder lines; riders and vehicles on them | Heuristic with assumed demand | 1 trip per resident per day, 25% capture, 168 riders per vehicle | No demand data for unserved areas; labelled in the app and in METHOD.md section 5 |
| Access and desert scores | Our index | 50% proximity + 50% frequency | Judgement calls, listed in METHOD.md section 5 |
| Fleet in the rationalisation and frequency models | Derived | 2 x ride time / headway | No vehicle counts exist |
| Demand in the frequency model | Proxy | Residents within 800 m split equally between patterns | No ridership counts exist |
| Step-free service | Flags from the TfC feeds, unverified | 10 routes + metro | OSM has 27 kerb or lift points in the Cairo extract |
| Shade | Modelled (shared heat product) | Buildings + tree cover, 15:00 on 15 July | Building heights are estimates |
| "Busy stop" in the shade shortlist | Proxy | Routes, scheduled vehicles, nearby residents | No boarding counts exist |
| TomTom-to-OSM match labels | Labelled by the analyst from overlays | 60 labels | Not a field check; headline numbers do not use the join |
| Population | Estimates | WorldPop 2020; CAPMAS-2018-controlled units | Two sources compared (rho 0.83 per hexagon) |
| Business-model numbers | Assumed, tagged [A] | Prices, contract counts, refresh budget, fare-pool shares | Nobody was asked to pay |
| Meta HRSL, Google Open Buildings, Microsoft footprints | Not used | | A second population source (CAPMAS hexagons, functional units) already serves as the cross-check |
| Arabic stop names | Missing in the source | 0 of 2,222 | Would need a field or crowd effort |

