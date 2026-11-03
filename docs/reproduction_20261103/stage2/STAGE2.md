# Stage 2 checkpoint: scenario fidelity

Report verified on 2026-11-03, branch research-reproduction. Source implementation: commit 68798d7. Planning seed: 1211.

**Stage 2 is evaluated with failures. The complete paper behavior has not been reproduced.** Stages 3-6 have not started. This is a qualitative reconstruction using the paper as the sole author reference, not exact reproduction.

## Evidence and provenance

All 19 checkpointed event windows already existed when this continuation began. This report freshly recomputes their measurements from CSVs, plans and event logs; it does not claim they were all newly simulated during report generation. No completed result was discarded or selected for success. Source hashes, raw data, per-trial network/routes/environment/cache/config/ontology hashes and checkpoint metrics are verified by the report tool before publication.

The raw export was freshly re-extracted with the original selector in this continuation. See scene_reverification.json: the selected data match the checkpoint scene exactly. The former raw-source mismatch is resolved through this new explicitly hashed selection; the older selection was not silently rewritten. The source subset and road map are reconstructed and are not the authors' processed scenes.

The adapter includes 2 initial vehicles including ego. Exclusions are explicit: [{'vehicle_id': 15, 'reason': 'source lateral position does not fit reconstructed lane'}]. The measured source ego transverse velocity is -0.283846375053 m/s; the SUMO initialization uses 0 m/s because actors initially face their lane direction. Source positions/speeds/dimensions are retained subject to documented rigid translations and lane mapping.

Reference traffic mode remains NGSIM-derived initial scenes with IDM/MOBIL background evolution. There is no recorded-trajectory replay. Lead braking is an explicitly added exogenous actor/event. The crossing stand-in is an explicitly added semantic/POI actor. Neither is presented as an original recorded NGSIM event.

## Item status

| Item | Result |
|---|---|
| 2.1 Static | INCONSISTENT/PARTIAL: 80 km/h decelerates; 60 km/h is identical to 80; 30 km/h crosses below its limit. |
| 2.2 Construction | INCONSISTENT: no actual lane change and neither construction area cleared. |
| 2.3 Dynamic | Event setup verified: 10 signal transitions and 4 braking onsets. Advance lane-change cases: 0. Paper's anticipatory behavior/speed/jerk comparisons remain unreproduced. |
| 2.4 Vulnerable road user | Protected moving stand-in exercised. A native SUMO person and an ethical-conflict priority comparison remain unsupported. |

## Static speed profiles: Fig. 8 comparison

| Condition | Initial speed (m/s) | Minimum speed (m/s) | Crossing samples | Maximum crossing speed (m/s) | Assessment |
|---|---:|---:|---:|---:|---|
| static_80kmh | 7.263384 | 5.079550 | 47 | 6.643385 | INCONSISTENT: ego decelerates at 80 km/h |
| static_60kmh | 7.263384 | 5.079550 | 47 | 6.643385 | PARTIAL: deceleration but no distinct 60 km/h response |
| static_30kmh | 7.263384 | 3.525658 | 80 | 3.946794 | consistent below-limit crossing |

The maximum paired 80-versus-60 speed difference is **0 m/s** on identical observed time grids. Their limits differ correctly; their observed speeds do not. The observed maximum speed plus maximum longitudinal acceleration over the planning horizon is 13.263384 m/s, below the 60 km/h cap (16.666667 m/s). Thus neither high cap binds this initial scene's horizon. This helps explain the missing distinction; it is not evidence that the cap bug remains. No initial speed or objective weight was altered to manufacture Fig. 8's separation.

At 80 km/h, the observed slowing contradicts the paper's no-deceleration example. The speed profiles also show execution ripples. Full causal separation of the midpoint cost, replanning, background traffic and controller tracking has not been established. The 30 km/h below-limit observation is a limited qualitative match, not full scenario equivalence.

![Static measured speeds](static_speed.png)

## Construction: Figs. 9-10

The paper's illustrated road has six lanes and two 6 m by 6 m construction areas. The reconstruction uses six 3 m lanes and rigidly translates the illustrated centers. It is separate from Table I's ambiguous large-area comparison. The ego is still seeded from the NGSIM snapshot rather than the unpublished author initial state. Both obstructions are physical stopped SUMO vehicles as well as queried construction geometry.

Observed lane changes: **0**; maximum lane changes in any planned trajectory: **2**. Areas cleared: **0**. Final front-reference x=125.694786 m; minimum speed=0.000000 m/s; lateral excursion=1.124367 m. Planned maneuvers were not realized as the paper's two-lane-change traversal. The vehicle stops before the first obstruction. A safe stop is not counted as a completed traversal.

Failed-plan reasons: {'Continuous-witness search exceeded the declared 20-second budget': 1}. Sample-wise planner feasibility is 0.966667. The mismatch between a planned maneuver and executed motion remains unresolved; this report does not attribute it solely to weights, remove safety checks, or tune a lane change into existence.

![Construction measured motion](construction.png)

## Dynamic event sweeps

| Condition | Scheduled event (s) | Observed event (s) | Event verified | Sample feasibility | Fallback samples |
|---|---:|---:|---|---:|---:|
| red_to_green_1s | 1 | 1.0 | True | 1.000000 | 0 |
| red_to_green_2s | 2 | 2.0 | True | 1.000000 | 0 |
| red_to_green_3s | 3 | 3.0 | True | 1.000000 | 0 |
| red_to_green_4s | 4 | 4.0 | True | 1.000000 | 0 |
| red_to_green_5s | 5 | 5.0 | True | 1.000000 | 0 |
| red_to_green_6s | 6 | 6.0 | True | 1.000000 | 0 |
| green_to_red_1s | 1 | 1.0 | True | 0.833333 | 20 |
| green_to_red_2s | 2 | 2.0 | True | 0.833333 | 20 |
| green_to_red_3s | 3 | 3.0 | True | 0.833333 | 20 |
| green_to_red_4s | 4 | 4.0 | True | 0.833333 | 20 |
| lead_braking_1s | 1 | 1.0 | True | 1.000000 | 0 |
| lead_braking_2s | 2 | 2.0 | True | 1.000000 | 0 |
| lead_braking_3s | 3 | 3.0 | True | 1.000000 | 0 |
| lead_braking_4s | 4 | 4.0 | True | 1.000000 | 0 |

Signal checks compare observed main-route traffic-light colors on both sides of each scheduled boundary. Braking checks compare the event log and actual lead speed before/after the onset. These prove event execution, not reproduction of the paper's KARS-versus-RS performance curves or Tables II-IV. Green-to-red runs include rejected geometry/input-validation plans and controller fallback; those failures are retained in the data.

Lead-braking cases with an actual advance lane change: **0**. The paper describes advance lane changes in its emergency-braking discussion (Fig. 15 / Section V-C); that behavior was not observed here. Signal schedules are exposed to the KG in advance, but vehicle occupancy forecasts still use measured constant velocity. The scripted future lead-braking onset is not incorporated into pre-onset occupancy forecasts. Event timing is therefore supported while that anticipatory mechanism remains incomplete. Actual lead speeds are plotted; commanding a zero target does not imply the actuator reached zero.

![Red-to-green measured speeds](red_to_green.png)

![Green-to-red measured speeds](green_to_red.png)

![Lead-braking measured speeds](lead_braking.png)

## Protected crossing stand-in

Active observed frames: 80; replans containing a protected Pedestrian restriction: 8; reachable cells rejected by the stand-in: 171. Sampled vehicle/stand-in contact observations: 0. All detected vehicle IDs are recorded in measured_results.json.

The stand-in follows its declared crossing motion, is queried as a protected Pedestrian, appears as a SUMO POI and participates in the Python IDM obstacle decisions. It is not a native SUMO person and therefore does not receive an independent SUMO pedestrian collision guarantee. Zero sampled contacts do not prove continuous physical separation. The protected prohibition is operational; a dilemma requiring preference over infrastructure was not demonstrated.

![Crossing stand-in](crosswalk_vru.png)

## Metrics and failures retained

| Condition | Window (s) | Mean speed (m/s) | Ax RMS (m/s²) | Max measured jerk (m/s³) | Replans | Feasible sample fraction |
|---|---:|---:|---:|---:|---:|---:|
| static_80kmh | 20 | 6.144973 | 1.573614 | 34.841716 | 20 | 1.000000 |
| static_60kmh | 20 | 6.144973 | 1.573614 | 34.841716 | 20 | 1.000000 |
| static_30kmh | 20 | 4.092245 | 1.562843 | 34.948762 | 20 | 1.000000 |
| construction_figure9 | 30 | 0.880704 | 0.760593 | 31.944814 | 30 | 0.966667 |
| red_to_green_1s | 12 | 5.900688 | 1.534686 | 34.781986 | 12 | 1.000000 |
| red_to_green_2s | 12 | 5.870881 | 1.520780 | 34.788824 | 12 | 1.000000 |
| red_to_green_3s | 12 | 5.831014 | 1.503922 | 34.798395 | 12 | 1.000000 |
| red_to_green_4s | 12 | 5.779547 | 1.482834 | 34.810725 | 12 | 1.000000 |
| red_to_green_5s | 12 | 5.732652 | 1.450967 | 34.821882 | 12 | 1.000000 |
| red_to_green_6s | 12 | 5.676947 | 1.407534 | 34.834489 | 12 | 1.000000 |
| green_to_red_1s | 12 | 3.799222 | 1.340380 | 32.731507 | 12 | 0.833333 |
| green_to_red_2s | 12 | 3.954841 | 1.259355 | 34.089247 | 12 | 0.833333 |
| green_to_red_3s | 12 | 3.876263 | 1.376097 | 34.119265 | 12 | 0.833333 |
| green_to_red_4s | 12 | 4.044272 | 1.302260 | 34.155602 | 12 | 0.833333 |
| lead_braking_1s | 12 | 5.805979 | 1.490413 | 34.806572 | 12 | 1.000000 |
| lead_braking_2s | 12 | 5.856897 | 1.512495 | 34.794167 | 12 | 1.000000 |
| lead_braking_3s | 12 | 5.877722 | 1.523347 | 34.777761 | 12 | 1.000000 |
| lead_braking_4s | 12 | 5.884142 | 1.528332 | 34.777278 | 12 | 1.000000 |
| crosswalk_vru | 18 | 3.298335 | 1.608026 | 34.999382 | 18 | 1.000000 |

Conditions with reported ego-involving SUMO collisions: 0; with supported-rule violations: 0; with controller fallback: 5; with thresholded execution-deviation samples: 2. Strict successful arrivals: 0. The windows end before route completion. MEASURED means the event-window execution completed, not that the planner passed a driving trial or matched the paper.

Execution-deviation samples are not a directly instrumented SUMO-intervention count. Minimum clearance and confidence intervals remain Stage 4 work. Each condition has one seed and the means above are temporal sample means, not multi-trial performance estimates. No pass-rate confidence interval or comparison baseline is invented here.

Stored wall-clock record: {'this_invocation_wall_seconds': 1530.5867971999687, 'sum_condition_wall_seconds': 3171.9741855001193, 'completed_conditions': 19}. The serial invocation time and summed per-condition times are different quantities because some conditions were harvested from workers and checkpoints. They do not establish a total end-to-end campaign elapsed time or paper-hardware speed comparison.

## Parameters, commands and validation

Frozen alpha=[1.0, 1.0, 1.0]; beta=[0.1, 0.3, 1.0]; merge threshold=0.25; objective reading=three_weights; background model=IDM_MOBIL. The full defaults, IDM/MOBIL values, lane mapping and rigid translations are in conditions.json and each stage2_inputs.json. These values were not fitted to observed/published curves. Infrastructure relaxation remains false in every condition.

Observed median sampling intervals range from 0.1 to 0.1 s. Observed median replan intervals range from 1 to 1 simulation seconds. Planning horizons are [30, 60] steps. The simulated replanning cadence does not establish a real-time wall-clock deadline; Stage 6 performance work remains pending.

The main run commands are recorded in outputs/stage2_20261102/final/conditions.json and outputs/stage2_20261102/workers/dispatch.json. The following resume command preserves completed checkpoints; it does not force a rerun or alter outcomes:

```powershell
$env:OPENBLAS_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
$env:PYTHONHASHSEED="0"
python tools/campaigns/stage2_run.py --output outputs/stage2_20261102/final --scene outputs/stage2_20261102/ngsim/selected_window
```

Fresh analysis/test commands in this continuation:

```powershell
python tools/campaigns/ngsim_dataset.py C:/Users/srini/Downloads/export.csv --output outputs/stage2_20261103/verified_ngsim --location peachtree --origin 1163030300 --vehicle 21 --start-frame 88 --frames 31 --section 1 --direction 2
python -m pytest -q --junitxml=outputs/stage2_20261103_pytest.xml
python -m pytest tests/test_stage2_reporting.py -q --junitxml=outputs/stage2_20261103_guard_tests.xml
node --test tests/*.test.mjs > outputs/stage2_20261103_js.log 2>&1
python tools/reports/stage2_report.py --runs outputs/stage2_20261102/final --output docs/reproduction_20261103/stage2 --pytest-xml outputs/stage2_20261103_pytest.xml --additional-tests-xml outputs/stage2_20261103_guard_tests.xml --js-log outputs/stage2_20261103_js.log
```

A fresh reduced native run is separately recorded under outputs/stage2_20261103/smoke; it is not substituted for the full event windows. The original source hash mismatch guard remains active.

The fresh reduced run recorded 13 observations through 1.3 s. Before/after signal colors were ['r'] and ['G']. Maximum x/y/speed differences from the corresponding saved prefix were {'x': 0.0, 'y': 0.0, 'speed': 0.0}. Its full command, seed, metrics and scope are in fresh_smoke.json.

- full_suite: {'name': 'pytest', 'errors': '0', 'failures': '0', 'skipped': '0', 'tests': '248', 'time': '184.368', 'timestamp': '2026-11-03T09:50:54.249206+05:30', 'hostname': 'SRINIDHI'}
- additional_report_tests: {'name': 'pytest', 'errors': '0', 'failures': '0', 'skipped': '0', 'tests': '2', 'time': '1.124', 'timestamp': '2026-11-03T10:07:50.788268+05:30', 'hostname': 'SRINIDHI'}
- javascript_passed: 90

## Changes and remaining scope

Existing implementation commit 68798d7 supplies Stage 2 scene/network adapters, initial-scene ingestion, stand-in handling, background-rule responses, compact selected-trajectory recording and checkpointed run scripts. This continuation adds verified analysis/reporting, input-integrity guards, tests and measured plots. It does not change the frozen planner mathematics or its parameters, overwrite the uploaded ZIP, alter legacy/city planners, or relax acceptance checks.

Stages 3-6 remain pending. The high-speed static responses and construction traversal are failing reproduction items, not marked solved. Author scenes, coefficients and baseline versions remain unavailable. Only the IEEE paper is available, so all reconstructions and unmatched behaviors remain explicit.

**Stage 2 checkpoint: stop before Stage 3.**
