# Cairo Microbus Map: pitch (GIW26, Track 1: Multimodal / Smart Navigation)

## Problem
Greater Cairo (about 21 M people inside our study box) moves mostly on informal microbuses and minibuses. Google Maps-style planners show the metro and almost nothing else, so riders learn routes by word of mouth, planners cannot see where service is missing, and nobody can combine microbus + metro + walking into one trip with a fare.

## Data (all sources real; what is modelled on top of them is listed in DATA_SOURCES.md)
* **Transport for Cairo / World Bank 2019 GTFS**: 602 routes, 2,222 stops, 9,810 trips, 15,500 route-km (both directions), 6 operator types (orange 14-seat, 8-seat, 29-seat coop, CTA bus, CTA minibus, Mwasalat Misr).
* **OSM metro** L1-L3 (89 stations, both line 3 services), **WorldPop** 100 m population, **geoBoundaries** districts, **TomTom** historical-traffic routing (440 calls) for peak/off-peak calibration. Fares: official 2026 metro tiers, CTA bus (13 EGP) and CTA-licensed minibus (19 EGP) fares; the microbus fare is modelled, fitted to the official March 2026 line fares of Giza and Cairo governorates, and flagged in the app. Metro headways come from official trips per day.
* Full list and what we could *not* get: `docs/DATA_SOURCES.md`, `docs/DATA_QUALITY.md`.

## Method (docs/METHOD.md, docs/OR_MODEL.md)
1. Clean and merge into one **validated multimodal GTFS** (0 errors, MobilityData validator). 1,685 impossible legs re-timed; calendar re-dated; fixes logged.
2. **TomTom calibration**: TfC says the 08:00 peak is 12% *faster* than midday; TomTom predicts the real slow period is 17:30 (+25% vs night). Run times rescaled per window. An ML model to predict route congestion **failed honest cross-validation** (R2 = -0.41 vs mean baseline), so we use the transparent rule.
3. **Own frequency-based RAPTOR** (Python + JavaScript twin running in the browser, 3-17 ms per query), outputs fastest / fewest transfers / cheapest with fares. Cross-checked: 0 mismatches Python vs JS (60 pairs), vs Dijkstra on a time-dependent graph, and vs Conveyal R5 (see METHOD.md).
4. **Spatial analysis**: population within 400/800 m of a stop, 45-minute reach by transit for 5,056 origin cells, transit-desert score, district table, step-free coverage, network graph metrics.
5. **OR models**: MILP max-coverage stop siting (proved optimal, 150 stops cover 2.2 M people vs 0.27 M random), MILP route rationalisation (10-16% below greedy), square-root-rule frequency allocation.

## Results (headline, all reproducible)
* Only **48%** of residents live within 400 m of a mapped stop, **73%** within 800 m; **5.7 M** people have no mapped stop within 800 m. Inside districts the survey reached: 51% / 77%.
* Worst districts by people without a stop within 800 m: Imbaba (0.49 M), Qanatir Al-Khayriyya (0.45 M), Badrashain (0.43 M), Qalyub (0.39 M), Auseem (0.38 M), Al Khanka (0.36 M). Imbaba now has the metro line 3 branch, which raises its share within 400 m from 45% to 48% but does not change the count beyond 800 m. Several of these (e.g. Ashmun, Shibin al-Qanatir) have **zero** mapped stops: survey gaps as much as service gaps.
* The network is hub-dominated: 94% of stops lie on trunks with 4+ routes; 37% of bus patterns have a near-duplicate (>= 70% shared stop clusters) route.
* **Accessibility gap**: 13 of 602 routes carry any wheelchair flag; counting metro as step-free, only 18% of residents are within 400 m of step-free service (37% within 800 m).
* Peak vs off-peak: the same trip gets about 14% slower between midday and 17:30 once TomTom's profile is applied.
* Proposed feeder corridors (`web/data/gaps.geojson`): 15 clusters of 26k-900k unserved residents joined by a straight line to the nearest hub or metro station (a clustering heuristic, not designed routes).

## New evidence (second pass, docs/GAP_ANALYSIS.md, TIME_OF_DAY.md, METHOD.md 7)
* **The stronger pitch is the gap, not the map.** On 4,500 real TfC OD trips (2021-24) routed with our RAPTOR and street-network walking and compared with TomTom car times: 15% of trips have no transit path; where one exists the car is faster for 99.9%, median 35 minutes slower (2.8x), 82% need a transfer, 51% two or more. Even with zero waiting the car wins 99% (91% if car is at the slow end of its interval). Kigali's motorcycle-vs-bus study found 93-96%; Cairo's mapped network is less competitive and the transfers come from route structure (3 candidate stops cut transfers only 91% to 82%, vs 79% to 43% in Kigali).
* **Price of fast access**: 0.54 EGP per minute saved (CI 0.48-0.60); taxi 0.67 at the official meter tariff and 2.0 at ride-hailing app prices, tuk-tuk 0.6, motorcycle 0.6 (tuk-tuk, motorcycle and car costs are assumptions).
* Time of day: TomTom puts the congestion peak at 17-18 h (x1.24 vs night), not 08 h; the 2019 TfC time profile is uncorrelated with it. Hourly model validated at 4.4% MAPE on held-out corridors (TomTom vs TomTom, not bus times).
* Deserts are statistically real: 9 of 12 hexagon-scan clusters are significant under a permutation null (Qanatir Al-Khayriyya, Al Tibbin, Al Khanka, 6 October, Giza west, Khsos). Headline coverage 48% has a 95% band of 41-55% and is biased low (missing stops).
* Disruption: the metro is the single point of failure for step-free riders (line 1 or 2 down: -34% to -39% of 45-minute reach vs -13% for everyone); a blocked top bus corridor costs the network under 2.5%: the microbus network is redundant.
* Shared functional population units leave the conclusions unchanged (48.4% vs 48.3% within 400 m, district ranks rho 0.97).
* **Heat (METHOD.md 7.5)**: the ground along residents' walks to their nearest stop averages 44.6 C (Landsat summer surface temperature at about 10:30, accuracy about 2 C; not air or felt temperature) and 24% of the walk is in modelled shade. The worst-served districts are **not** the hottest (district Spearman -0.21, 95% CI -0.50 to 0.10; walk temperature vs car gap 0.05, -0.29 to 0.37): the least-covered districts are irrigated Delta fringe. Cool-route rerouting saves 1.3% on average (heat project), so the action is shade at a shortlist of busy, hot, unshaded stops (Mazlaqan Al Deweqa, Al Salam, Marioteyya Ring Road station).
* Not supported: demand for an app, mode-switch, real microbus times (no GPS), thermal comfort or health outcomes (surface temperature only).

## Business model (docs/BUSINESS_MODEL.md, reviewed critically)
Not a venture business on its own. Credible path: **donor/government-funded open data + B2G planning tool** (transit-desert and rationalisation reports for governorates, TfC, CTA), second leg an **API/refresh retainer** for navigation and ride-hailing apps, with fare-payment and ads as options. Comparables: Moovit (~$900M exit, scale + data), Swvl (large SPAC valuation, $1.3M profit FY2025), Digital Matatus / Trufi (grant funded). SOM about $0.1-0.5M/yr (assumption). Kill risks: no institutional owner for updates, unclear rights to the 2019 data (and the 2016 metro feed is non-commercial), Google/Moovit ingesting it free, driver hostility.

## 10-minute video storyboard
| Time | Scene | Visual |
|---|---|---|
| 0:00-0:45 | Hook: "Most Cairenes ride a bus that is not on any map." Zoom out from a Google-style metro-only map to our orange bundle of 605 routes. | Map reveal, line widths by frequency |
| 0:45-1:45 | The data: TfC GTFS, metro, population, TomTom; what we did not get. | Source cards, DATA_SOURCES table |
| 1:45-3:15 | Live demo: click Giza Square to City Stars; at 08:00 the fastest is 78 min with 4 boardings (about 43 EGP, microbus legs estimated) vs 112 min on a single CTA bus at the official 13 EGP; toggle Peak/Midday/Evening/Night. | Web app, itinerary chips |
| 3:15-4:15 | Journey two: Helwan to Heliopolis by metro M1+M3; show fare tiers. | Animated route flow |
| 4:15-5:30 | The surprise: TfC vs TomTom time-of-day disagreement; ML failure shown honestly. | Two curves, CV table |
| 5:30-6:45 | Transit-desert map and district table; 5.7 M with no stop; survey-gap caveat. Fly through the 3D mode (`?view=3d&orbit=1`); surface-temperature overlay and the shade shortlist. | Desert layer, KPI cards, 3D orbit, Evidence > Heat |
| 6:45-7:45 | OR models: MILP places 150 stops, 2.2 M people; rationalisation; frequency allocation. | Gap lines, bar compare |
| 7:45-8:30 | Accessibility gap: 13 of 602 routes flagged. | Step-free coverage figure |
| 8:30-9:30 | Business model: B2G + API, honest verdict and risks. | Revenue/risks slide |
| 9:30-10:00 | Close: validated feed, reproducible repo, next step = GPS-trace refresh with drivers (Digital Matatus style). | Repo, QR |
