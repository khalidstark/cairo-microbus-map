# Operations-research models

All code: `src/or_models.py` (MILPs solved with HiGHS through `scipy.optimize.milp`, no commercial solver), router in `src/router.py` / `web/router.js`. Raw numbers: `data/processed/or_results.json`. Machine: MacBook, single run, wall-clock times.

## 0. Routing: what is solved and what is not
**Sets**: stops S (2,305), patterns P (1,096 directional lines), windows W (9 service windows 06:30-23:00). **Model**: frequency-based network, expected wait at a boarding = min(h/2, 30 min) where h is the headway of the pattern in the window containing the boarding time; walking = 1.3 x straight line at 1.25 m/s, only access/egress (<=800 m) and transfers (<=400 m, never walk-walk).
**Algorithm**: round-based RAPTOR, one round per boarding (K = 4, i.e. up to 3 transfers), earliest arrival. *Fastest* = min arrival over rounds; *fewest transfers* = lexicographic (boardings, arrival); *cheapest* = lexicographic (fare, arrival) over the per-round Pareto journeys (time, boardings, fare). This is a **Pareto-by-round approximation**, not an exact label-setting bicriteria search: a cheaper journey that uses more boardings than the cap, or one that is not the earliest at its boarding count, can be missed.
**Fare** per boarding: microbus `min(20, max(5, round2(3.5 + 0.7*km)))` EGP (assumption calibrated to two sourced anchors, see DATA_SOURCES.md); metro tiers 10/12/15/20 by stations (<=9/16/23/>23).
**Verification** (all in `tests/` and `data/processed/`):
* Python vs JavaScript twin: 60 random OD pairs, 0 mismatches in arrival, fare, boardings (`tests/gen_parity.py`, `tests/parity.js`). An order-dependent walk-walk chaining bug was found by this test and fixed.
* RAPTOR vs Dijkstra on a time-dependent (board/ride/alight/walk) graph, unlimited transfers, 32 reachable pairs: RAPTOR K=4 identical on 71.9% (max excess 15.2 min, all from the 4-boarding cap), K=8 identical on 93.8% (2 pairs still differ, not investigated further). RAPTOR 64 ms/query in Python vs Dijkstra 506 ms; the JS version answers in 3-17 ms.
* Conveyal R5 (r5py) cross-check: see `docs/METHOD.md`.

## 1. Max-coverage stop placement in transit deserts (MCLP, MILP)
* Sets: demand cells I (9,942 cells of 500 m with >= 50 residents and no stop within 400 m; 11.0 M people), candidate sites J (6,340 of those cells with >= 400 residents).
* Variables: y_j in {0,1} open a new stop at j; z_i in [0,1] cell i covered.
* Max sum_i pop_i z_i  s.t.  z_i <= sum_{j: d(i,j)<=400 m} y_j ;  sum_j y_j <= p.
* Baselines: greedy, and random siting of p stops.

| p new stops | MILP newly covered | Greedy | Random | MIP gap | Solve time |
|---|---|---|---|---|---|
| 50 | 0.97 M | 0.97 M | 0.08 M | 0.0% | 11.8 s |
| 150 | 2.21 M | 2.21 M | 0.23 M | 0.0% | 10.4 s |
| 400 | 3.86 M | 3.86 M | 0.74 M | 0.0% | 10.6 s |

Honest reading: the optimum equals greedy here (cells are nearly disjoint at 400 m, so the objective is close to modular); the MILP's value is the **certificate of optimality**, and both beat random siting by 5-13x. 150 well-placed stops would cover 2.2 M people, ~10% of the study area.

## 2. Route rationalisation (MILP set-multicover with frequency retention)
* Sets: bus patterns B (1,090), stop clusters C (stops merged within 150 m).
* Parameters: tph_b = peak departures/hour (08:00 window), F_b = vehicles needed = 2 x end-to-end ride time / headway, orig_c = sum of tph_b over patterns visiting c, req_c = max(min(rho * orig_c, 12), min(orig_c, 1)).
* Variables x_b in {0,1} keep pattern b.
* Min sum_b F_b x_b  s.t.  sum_{b serves c} tph_b x_b >= req_c  for all c.
* Baseline: greedy removal of patterns with the highest fleet/frequency ratio while constraints still hold.

| rho (frequency retained per stop cluster) | Patterns kept (MILP) | Fleet before -> after (MILP) | Greedy fleet | Gap | Time |
|---|---|---|---|---|---|
| 0.3 | 423 / 1,090 | 4,242 -> 1,505 | 1,803 | 2.1% | 120 s (limit) |
| 0.5 | 473 | 1,872 | 2,118 | 1.2% | 120 s (limit) |
| 0.7 | 537 | 2,086 | 2,329 | 0.6% | 2.4 s |

The MILP is 10-17% better than the greedy baseline at equal service constraints. **Caveat (important)**: fleet is a *derived* quantity from TfC's estimated headways and run times, not an observed vehicle count, and the 12 dep/h cap means "retaining 70%" is cheap where headways are already very short. Read the output as "the surveyed network contains a large amount of overlapping service" (37% of patterns have a different route with >= 70% identical stop clusters), not as a savings forecast. No passenger-level demand is in the model.

## 3. Fleet / frequency allocation (convex programme, square-root rule)
* Variables f_p > 0 departures/hour; parameters d_p (demand proxy: residents within 800 m of a stop, split equally between patterns at that stop), c_p round-trip hours.
* Min sum_p d_p / (2 f_p)  s.t.  sum_p c_p f_p = B (the current fleet, 4,242 vehicle-equivalents), 0.5 <= f_p <= 120.
* KKT solution f_p = lambda sqrt(d_p / c_p) (Mohring square-root rule), found by bisection on lambda.
* Result at the *same* fleet: demand-weighted mean wait 28.7 min -> 11.0 min (-62%). Same caveat as above: the baseline is TfC's headway estimates and d_p is a coarse proxy, so the *size* of the gain is an upper bound; the direction (shift service from over-served duplicates to high-population patterns) is robust.

## 4. What I did not do
* Exact multicriteria (Pareto label-setting) routing; transfer-penalty tuning; network design that adds *new routes* (only new *stops* are optimised; the proposed feeder lines in `web/data/gaps.geojson` are a clustering heuristic: DBSCAN on desert cells, joined by a straight line to the nearest hub or metro station).
* ML for demand: tried and rejected, see docs/METHOD.md (negative result).


## Extension: gap-weighted stop siting (`src/or_gap_weighted.py`)
Same max-coverage MILP (HiGHS, 400 m cover, candidates = cells with >= 400 residents and no stop within 400 m) solved with two objectives: (A) residents covered; (B) residents x gap weight, weight = clip((district median transit-minus-car gap + 40 x share without any transit path) / city value, 0.5, 2.0), districts with < 25 survey trips get 1. Each solution is scored on both objectives (price of targeting).
WorldPop grid, p = 150 new stops: A covers 2.21 M; B covers 2.14 M (-2.9% plain coverage) and gains +2.1% on the weighted objective; 131 of 150 sites are shared. p = 50: -8.5% / +5.9%; p = 400: -1.3% / +1.1%. On the shared functional units (p = 150): -0.66% / +0.91%, 124 of 150 shared. Reading: siting priorities are robust to the gap weight; targeting the worst-served districts costs little coverage but also gains little, because the same peripheral cells dominate both objectives. The gap itself is mostly routing/headway-driven, not stop-count-driven (candidate-stop sensitivity in GAP_ANALYSIS.md), so adding stops is necessary but far from sufficient.
Disruption (METHOD.md 7.2) is evaluated, not optimised: a resilience-weighted siting model is the natural next step.
