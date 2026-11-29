# References: what we looked at, what we used

All repositories were cloned shallow into a scratch folder and **read, not run**. Dates are the last commit in the clone.

| Source | What it is | Licence | Used? |
|---|---|---|---|
| [transportforcairo/GCR-Transit-Data](https://github.com/transportforcairo/GCR-Transit-Data) (last commit 2020-03-26) | Transport for Cairo (TfC) / World Bank project "Public Transit in the GCR": GTFS `20190729_GTFS_CTA-Paratransit` (602 routes, 2,222 stops, 9,810 trips, frequencies), plus Stops/Trips shapefiles | CC BY 4.0, required attribution text reproduced in README of this repo | **Core data.** GTFS only (shapefiles not needed, they duplicate it). |
| [transportforcairo/Metro-GTFS](https://github.com/transportforcairo/Metro-GTFS) (2016-10-12) | 2016 GTFS of metro (feed says 3 lines, L3 only Attaba-Ahram), 128 stop_times rows | **CC BY-NC 4.0** (non-commercial) | Only used to *measure* metro inter-station speed (37.2 km/h) and dwell (25 s). Its stops/trips are **not** in our feed, because of the NC licence and because OSM is more current. Flagged in the business model. |
| [WafikSleim/egypt-transportation-planner](https://github.com/WafikSleim/egypt-transportation-planner) (2026-11) | Non-profit OTP + FastAPI + Flutter planner on the same TfC feeds; own metro L3 feed built from Wikidata coordinates | AGPL-3.0 | **Ideas only, no code/data copied.** Useful: confirms the TfC feed routes in OTP (1,013 routes/3,139 stops over 3 feeds); the lesson that metro L3 is missing from TfC; Arabic names as a UX requirement; fares as a separately maintained table. Not useful: Flutter/OTP stack needs a server. |
| [brayomumo/Digital-matatu-GTFS](https://github.com/brayomumo/Digital-matatu-GTFS) (2019) | Despite the name this is a **Django survey app** (commuter question/choice tallies, Heroku Procfile) with no GTFS | none stated | Not used. Listed so reviewers do not assume it holds the GTFS. |
| [willgeary/NairobiTransportationNetwork](https://github.com/willgeary/NairobiTransportationNetwork) (2017) | The real Digital Matatus GTFS (133 routes, 2,800 stops, 265 trips) and a Processing animation + wrangling notebook | not stated | **Visual-style inspiration** (bold coloured corridor bundles, animated flows). Data not used (Nairobi). Useful as proof that a hand-mapped paratransit GTFS works with standard tools. |
| [Hackcessible/hackcessible-webapp](https://github.com/Hackcessible/hackcessible-webapp) (2015) | Stub: README says the project moved to AccessMap/AccessMap-webapp | n/a | Idea only: pedestrian routing with curb-ramp/crossing/slope data (AccessMap). We took the *concept* of an accessibility layer, but OSM Cairo has too little footway/kerb tagging to route on (see `docs/DATA_QUALITY.md`). |

## Methodology references (not repos)
* **Digital Matatus** (University of Nairobi, Columbia CSUD, MIT Civic Data Design Lab; [MIT DUSP](https://dusp.mit.edu/projects/digital-matatus), [Atlas of Popular Transport](https://atlasofpopulartransport.mit.edu/nairobi)): GPS-phone traces of all 135 matatu routes converted to GTFS (first release 2014, re-collected 2018, software that diffs old/new routes), plus stakeholder engagement with operators. Lessons we copy: frequency-based GTFS for informal service, a visual map people recognise, engagement with operators. We do **not** collect traces in this hackathon; we use TfC's 2019 survey.
* **Trufi Association** ([OSM wiki](https://wiki.openstreetmap.org/wiki/Trufi_Association)): Hamburg NGO; AGPL journey-planner app on OSM data for informal transport (Cochabamba, Accra "Trotro"). Relevant to the business model (open-source + city-by-city deployments).
* **"Not Without My Bike"**: searched, could not identify a verifiable project with this name; not used.

## Router choice
| Option | Verdict |
|---|---|
| OpenTripPlanner | Java server; the WafikSleim project shows it works on TfC data. Rejected for the demo: needs a hosted backend and a 3.4 GB graph (per their notes), so a static video demo and phone use would break. |
| r5py / Conveyal R5 | Handles `frequencies.txt` natively and is the right *reference* for validating us; needs Java (available) and an OSM PBF. Used only for cross-checks if time permits (see `docs/METHOD.md`). |
| gtfs-kit | Used for reading feeds and sanity statistics (v14 has no validator, so we use the MobilityData GTFS validator v8.0.1 jar). |
| peartree / pandana / OSMnx | peartree is a stale graph builder; pandana/OSMnx need a walkable OSM network that is too sparse in Cairo and large on disk. Walking is modelled as 1.3 x straight line at 1.25 m/s. |
| RAPTOR (Delling, Pajor, Werneck 2012) | **Chosen.** Round-based, no preprocessing, trivially portable. We wrote our own frequency-based variant (expected wait = headway/2, capped 30 min) in Python (`src/router.py`) and JavaScript (`web/router.js`, runs in the browser). Python/JS parity is tested. Open-source RAPTOR implementations exist (e.g. in JS/Python) but were not audited, since none handles frequency-only feeds with fares as needed. |
