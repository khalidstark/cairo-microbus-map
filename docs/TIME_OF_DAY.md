# Time-of-day travel times (CoarseETA-style) and the TomTom-to-OSM join

Scripts: `scripts/tomtom_hourly.py`, `scripts/tomtom_freeflow.py`, `src/tomtom_client.py` (cached), `src/tod_model.py`, `src/gap_tod_compare.py`; join: `scripts/tomtom_flow_sample.py`, `src/tomtom_osm_join.py`, `src/tomtom_osm_calibrate.py`. Outputs: `data/processed/tod_model.json`, `network_hourly.json` (also `web/data/network.json`), `tomtom_osm_join_quality.json`.

## The problem we had
The 2019 TfC survey gives ONE headway and ONE run time per route all day, with a profile that says the 08:00 peak is 12% faster than midday (TfC median). TomTom says the opposite (the slow period is 17:30). The first fix rescaled run times with a 5-point TomTom profile.

## What we did now (RES_030 CoarseETA idea)
CoarseETA turns a free-flow ETA from an open router into a time-of-day ETA using the trip's ranking percentile and a coarse aggregate traffic multiplier. We have no OSRM-style free-flow router for buses, so:
* **Aggregate data**: TomTom Routing historic-traffic travel time, Sunday 2026-12-06 (a working day in Egypt), 44 bus corridors (first / middle / last stop of sampled TfC patterns, all operator types), **every hour 06-22 plus 03:00**: 792 cached calls. Free flow = TomTom `noTrafficTravelTimeInSeconds` (equals the 03:00 time to within a few seconds).
* **Model**: travel time(h, trip) = free-flow x exp(a_h + b_h x (z - 0.5)), where z is the corridor's percentile rank by free-flow time (long trips behave differently) and a_h, b_h are fitted per hour with ridge shrinkage.
* **Network**: `src/tod_model.py` rebuilds the network with 17 hourly run-time windows: each bus pattern's 13:00 times scaled by R(h, z) / R(13:00, z); metro unchanged (own right of way); headways unchanged (see limits). The JS router reads the same file (60 Python/JS parity cases, 0 mismatches).

## Result (TomTom medians relative to free flow, 95% bootstrap CI over corridors)
06:00 x1.02; 08:00 x1.08 (1.06-1.10); 09:00-14:00 about x1.09-1.10; 17:00 x1.23 (1.21-1.26); **18:00 x1.24 (peak)**; 20:00 x1.10; 22:00 x1.00. The congestion peak is 17-18 h, not 08 h. The TfC raw profile is uncorrelated with TomTom across corridors (Spearman 0.04, -0.03, -0.10 at 08, 18, 21 h, n = 44): the TfC time profile carries no usable congestion signal.

## Validation (leave-corridor-out, 11 folds; predicting TomTom travel time of held-out corridors at every hour)
| Model | MAPE | MAE | bias |
|---|---|---|---|
| Free flow only | 9.8% | 185 s | -9.8% |
| Old 5-point profile (3, 8, 13, 17.5, 21 h) applied to night time | 4.7% | 83 s | 0.0% |
| Hourly median multiplier | 4.4% | 81 s | +0.2% |
| **CoarseETA: hour x percentile** | **4.35%** | **78 s** | +0.1% |

Split-conformal 90% interval on the log error: +/-10.4% (coverage on held-out corridor halves 89.1% mean, worst split 73%).
**Honest reading**: the hourly model beats the old 5-point profile by only 0.35 points MAPE on average (mostly at 06-07 h and 22 h); the percentile term adds little with 44 corridors. This validates a **TomTom profile on unseen corridors, not bus times**: there are no GPS or boarding records for Cairo microbuses, so bus run times at hour h remain "TfC level x car-congestion profile" (assumes buses feel congestion like cars; gamma = 1 in `tod_model.py`, argument 0.5 halves the pass-through).
**Second timing source**: a 3-hour Saturday-afternoon Flow log from the sibling cairo-traffic project (3 Nile bridge corridors) gives multipliers 1.07 / 1.21 / 1.47 (means at 12 / 13 / 14 h): the same order as our 1.09-1.10, one afternoon, other road class, so a consistency check only.

## Effect on journeys
Paired on 1,271 OD trips (`data/processed/gap/gap_tod_compare.json`): median door-to-door change between the 9-window calibrated network and the hourly one is about 0 min (p10 to p90 of the ratio 0.95-1.04). The time-of-day fix is correct in direction (evening peak) but small next to the 35-minute modelled transit-vs-car gap; the remaining time-of-day weakness is the **single headway per route**, which no available data can fix.

## TomTom-to-OSM edge join (RES_083)
TomTom Flow Segment Data (zoom 14) gives a segment polyline per query point (127 unique points: 44 corridor midpoints + random stops; segments are long, mean 6.7 km). Each segment is matched to its best OSM road way (coverage of the TomTom line within 15 m x cos(bearing difference)). **60 matches were hand-labelled wrong / partial / full by the analysing agent from rendered overlays (not a field check)**: 39 full (65%), 9 partial (15%), 12 wrong (20%). Raw score calibration error (ECE): 0.26 if partial counts as correct, 0.16 if it counts as wrong, the same split-by-reading effect RES_083 reports; **isotonic regression (5-fold CV) cuts it to 0.06 / 0.05**. In the 0.5-0.85 score band, 23 of 27 are full and 4 partial, none wrong. A three-class logistic model reaches 73% CV accuracy and an 80% conformal prediction set averages 1.15 classes. n = 60 is small, so these are indicative. All headline times use TomTom route travel times directly (no edge join), so the join error does not enter the headline numbers.
