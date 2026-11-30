# Cairo Microbus Map

Digital-Matatus-style map and multimodal journey planner for Greater Cairo's informal microbus / minibus network + metro + walking, with transit-desert and accessibility analysis, OR models and a business case. GIW26 Cross-Faculty Geospatial Hackathon, Track 1.

**Run the demo**: `cd web && python3 -m http.server 8765` then open http://localhost:8765 (static; routing runs in the browser, `web/router.js`).

| Path | What |
|---|---|
| `web/` | MapLibre app (line map, click-to-route, time toggle, desert layer, insights); `web/screenshots/` |
| `data/processed/cairo_multimodal_gtfs.zip` | Validated merged GTFS (605 routes, 2,305 stops) |
| `data/processed/*.json, *.csv` | Calibration, OR results, district table, R5 validation |
| `src/` | Feed build, router (`router.py`), analysis, OR models |
| `scripts/` | Data fetchers (OSM, TomTom, R5 cross-check) |
| `tests/` | Python/JS router parity test |
| `web/analysis.js` | Evidence tab: transit-vs-car gap, time of day, disruption, scan significance, population units, heat exposure (`src/heat_exposure.py`) |
| `docs/` | GAP_ANALYSIS, TIME_OF_DAY, PITCH, METHOD, OR_MODEL, BUSINESS_MODEL, DATA_SOURCES, DATA_QUALITY, REFERENCES |

Reproduce: `python3 -m venv .venv && .venv/bin/pip install pandas numpy geopandas shapely pyproj pyarrow requests gtfs-kit scikit-learn scipy matplotlib networkx rasterio` then see the pipeline order in `docs/METHOD.md`. Raw data (370 MB) is not committed; the TomTom key is read from a local `.env` and never stored.

Attribution: contains data created by Transport for Cairo (TfC) under the "Public Transit in the GCR" project sponsored by the World Bank (CC BY 4.0); OpenStreetMap contributors (ODbL); WorldPop (CC BY 4.0); geoBoundaries (CC BY 3.0 IGO); TomTom Routing API.
