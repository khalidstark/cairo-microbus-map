# Cairo Microbus Map

Digital-Matatus-style map and multimodal journey planner for Greater Cairo's informal microbus / minibus network + metro + walking, with transit-desert and accessibility analysis, OR models and a business case. GIW26 Cross-Faculty Geospatial Hackathon, Track 1.

**Run the demo**: `cd web && python3 -m http.server 8765` then open http://localhost:8765 (static; routing runs in the browser, `web/router.js`).

**3D mode** (the `3D` button, or `?view=3d`, add `&orbit=1` for a rotating camera): extruded buildings, routes stacked above the city, stops as columns sized by routes served, vehicles simulated from each route's headway for the chosen hour, and the chosen journey as an arch. The building tiles (150 MB, GlobalBuildingAtlas, z12-14) are shared between projects and **not committed**; link them once:

```
ln -s /Users/khalid/projects/_shared_data/tiles/buildings web/tiles3d
```

`web/tiles3d` is git-ignored. Without the link 3D still works, only without buildings. deck.gl 9.0.38 is vendored in `web/vendor/` and loaded on first use of 3D.

| Path | What |
|---|---|
| `web/` | MapLibre app (line map, click-to-route, time toggle, desert layer, insights, 3D mode in `view3d.js`); `web/screenshots/` |
| `data/processed/cairo_multimodal_gtfs.zip` | Validated merged GTFS (605 routes, 2,305 stops) |
| `data/processed/*.json, *.csv` | Calibration, OR results, district table, R5 validation |
| `src/` | Feed build, router (`router.py`), analysis, OR models |
| `scripts/` | Data fetchers (OSM, TomTom, R5 cross-check) |
| `tests/` | Python/JS router parity test |
| `web/analysis.js` | Evidence tab: transit-vs-car gap, time of day, disruption, scan significance, population units, heat exposure (`src/heat_exposure.py`) |
| `docs/` | GAP_ANALYSIS, TIME_OF_DAY, PITCH, METHOD, OR_MODEL, BUSINESS_MODEL, DATA_SOURCES, DATA_QUALITY, REFERENCES |

Reproduce: `python3 -m venv .venv && .venv/bin/pip install pandas numpy geopandas shapely pyproj pyarrow requests gtfs-kit scikit-learn scipy matplotlib networkx rasterio` then see the pipeline order in `docs/METHOD.md`. Raw data (370 MB) is not committed; the TomTom key is read from a local `.env` and never stored.

Attribution: contains data created by Transport for Cairo (TfC) under the "Public Transit in the GCR" project sponsored by the World Bank (CC BY 4.0); OpenStreetMap contributors (ODbL); WorldPop (CC BY 4.0); geoBoundaries (CC BY 3.0 IGO); TomTom Routing API.
