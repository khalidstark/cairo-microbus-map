# Data quality, fixes and caveats

## Validation
* TfC GTFS as downloaded (MobilityData validator 8.0.1): **0 errors**, warnings: `expired_calendar` (ended 2021-09-29), `stops_match_shape_out_of_order` x280, `fast_travel_between_consecutive_stops` x9, mixed-case names, missing feed contact.
* Our merged feed `data/processed/cairo_multimodal_gtfs.zip` (4.3 MB, 605 routes, 2,311 stops, 9,818 trips, 223,028 stop_times; validator re-run 2026-11-30): **0 errors**, 2 warning types (`stops_match_shape_out_of_order` x280 inherited from loop routes, mixed-case names x4). First merge attempt had 3 error types (duplicate fare ids, float wheelchair flags, missing agency_id in fares), all fixed.

## Fixes applied (`src/build_feed.py`, log in `data/processed/fixes.json`)
| Fix | Rows | Why |
|---|---|---|
| Calendar re-dated to 2026-11-01..2027-12-31 | 1 | Source expired 2021. **Assumes the 2019 survey still describes service in 2026** (7 years; fares rose several times, the network has certainly changed). |
| Headway floor of 60 s | 36 windows | Source has headways down to 12 s on a single route, not credible. |
| Legs >80 km/h or <= 0 s re-timed at 25 km/h | 1,685 stop-to-stop legs | Visible in raw stop_times; later stops shifted. The validator flags only 9 because its threshold is higher. |
| Headways > 2 h kept | 1,314 windows | Flagged as low confidence (sparse or poorly sampled). |
| TomTom time-of-day calibration of run times | 222,804 stop_times | See METHOD.md. |
| Metro added from OSM; times from measured TfC metro speed | 89 stations, 8 trips | TfC metro feed is 2016 and L3 partial. Line 3 uses two OSM relations (to Cairo University and to Rod El-Farag Axis); until 2026-11-30 the second was left out by mistake. Headways from official trips per day. |
| Fares as `fare_attributes`/`fare_rules` per agency | 45 fares / 602 rules | CTA bus and CTA-licensed minibus: official flat fares. Others: modelled full-line fare. Metro: official tiers. See DATA_SOURCES.md. |

## Findings about the source data (the "honest" list)
1. **Headway is constant all day for every route** (one value per route direction; 9 windows share it), so TfC cannot express a true peak/off-peak frequency difference. Our peak/off-peak toggle therefore changes **run times** (calibrated with TomTom) and service span, not headways.
2. **TfC's run-time profile disagrees with TomTom**: TfC says 08:00 is 12% *faster* than midday and 06:30 is 22% faster; TomTom predicts 08:00 about equal to midday and 17:30 the slowest (+25% vs 03:00). We rescaled per window. Evidence: `data/processed/calibration.json`.
3. **TfC buses are about 1.65 x slower than TomTom car travel time** over the same corridors (median TfC commercial speed 17.2 km/h vs car 33-37 km/h; correlation 0.67), consistent with stopping but unverifiable without GPS.
4. **Coverage is central/inner Cairo biased** (TfC's own README). 2,222 stops for ~21 M people, 1,205 physical stop clusters at 150 m. 94% of stops lie on trunks served by >= 4 routes, i.e. there are very few low-frequency feeder stops. Where our map shows "no service" the cause can be missing survey rather than missing buses. 9 districts have zero mapped stops.
5. **No Arabic names** in any TfC stop (0 of 2,222); the web search box supports Arabic but cannot match what is not there.
6. **Wheelchair flags are almost absent**: 13 of 602 routes carry any flag (10 accessible, 3 not), 3 of them microbus; 589 unknown. Metro "accessible" is asserted by the 2016 TfC feed and unverified (station lifts and platform gaps unknown).
7. Stop IDs are random word triples (e.g. `averts.hockey.woof`) with no stable identity across surveys.
8. Population (WorldPop 2020, 100 m, constrained by modelling) is an estimate; 21.3 M inside the box is plausible for Greater Cairo but district totals are uncertain.
9. TomTom `departAt` values are historical-traffic *predictions* for a future Sunday, not observed speeds, and describe cars on roads, not microbuses.


## Second-pass quality notes
* Headway: still ONE per route all day (TfC); the hourly network changes run times only. Time-of-day validation is TomTom-vs-TomTom on held-out corridors (4.4% MAPE), not bus data.
* Transit times in the gap analysis are modelled; car times for 4,500 trips come from a 520-call TomTom sample plus a log-log model (CV MAPE 17.7%).
* Gap routing bug found and fixed (a stop shared by origin and destination candidate sets masked real rides; journey back-tracking lost access legs): results were rerun and are monotone in the number of candidate stops.
* TomTom-OSM join: 60 hand labels by the analysing agent, not a field survey.
* Step-free: 10 routes flagged accessible (+3 flagged not accessible); OSM has 2,915 steps ways and 27 kerb/elevator points: stop-level step-free quality is not assessable.
* Population units: unit-level accuracy unmeasured (see the shared README); WorldPop 2020 vs CAPMAS 2018 disagree per hexagon (rho 0.83).
