# Stage 2b: measured reproduction-failure diagnosis

2026-11-03 · branch `research-reproduction` · seed 1211. **Stage 2b investigation complete; qualitative reproduction remains incomplete. Stage 3 has not started.** No values were fitted to the published figures. No acceleration, velocity, collision, road-boundary or traffic-rule check was relaxed. Reference execution remains NGSIM-derived initial scenes with IDM/MOBIL background commands, never NGSIM trajectory replay.

## Stages 0 and 1, reported first

These are archived measurements, not new arrival experiments. Sources: [Stage 0](../../reproduction_20261102/STAGE0.md), [Stage 1](../../reproduction_20261102/STAGE1.md), and their saved JSON diagnostics.

| Finding | Confirmed/refuted and measured outcome |
|---|---|
| Default global cap shadows posted limits | Confirmed in Stage 0. Effective 80/60/30 caps changed from 16/16/8.333333 to 22.222222/16.666667/8.333333 m/s. |
| Safety relaxation enabled by default | Refuted: already false. Campaigns explicitly force false. Stage 1 recorded 0 would-trigger events in 11 fixtures, not a population estimate. |
| Eight-second run timeout suitable for arrivals | Refuted. Default replaced by a route-length/initial-speed timeout; event-window smokes still count non-arrival as failure. |
| Pooled aggregation supplies uncertainty | Refuted. CIs and condition-aware aggregation remain deferred to Stage 4. |
| Nine construction SQP/planning failures mean no geometric solution | Refuted. Original selected histories failed the joint LP; alternative histories were LP-feasible, but SLSQP returned status 8 on all nine. Integrated failures changed **9/9 → 0/9** after the Stage 1 solver/formulation repair. |
| Fig. 5b tightening | Implemented as documented axial forward/backward reconstruction, without expanding bounds. All nine saved construction corridors tightened 30 layers; passing 30-/60-step snapshots tightened 18/36 layers. Independent full-horizon min/max LP checks pass with 1e-8 test tolerance. |
| Convex-QP comparison | 66 saved-input combinations: 63 accepted, 3 rejected standalone SLSQP results. Direct QP **22/22**, hybrid **22/22**; largest accepted construction SQP/QP objective difference with revision enabled **2.20569518206e-9**. Thus standalone SQP is not universally repaired. |
| All retained continuous states viable | Not established. Optional outer prepass removed 61 original cells and tightened 255; the known bad state disappeared. Exact suffix mode exceeded its measured 1.020 s budget. Default graph viability is not an all-states continuation certificate. |

## 2b.1 Static speed limits

The prohibited longitudinal-speed set is the **open** interval `(cap, +∞)`; equality to the cap is allowed. `caps_before.json` and `caps_after.json` retain every queried source set. Experimental-zone query: (70, −4.8); crosswalk query: (435, −4.8), in metres.

| Road limit | Experimental effective set, before and after | Crosswalk before: ordinary / paper path | Crosswalk after: both paths |
|---|---|---|---|
| 80 km/h | (22.2222222222, +∞) m/s | (5, +∞) / (22.2222222222, +∞) | (22.2222222222, +∞) |
| 60 km/h | (16.6666666667, +∞) m/s | (5, +∞) / (16.6666666667, +∞) | (16.6666666667, +∞) |
| 30 km/h | (8.33333333333, +∞) m/s | (5, +∞) / (8.33333333333, +∞) | (8.33333333333, +∞) |

At the experimental point both `experimental_speed_zone` and `road_limit` prohibit the same set. At the crosswalk `crossing_advisory` and `road_limit` now prohibit the same set. Their union therefore equals the printed effective interval. The crosswalk cap now uses the scenario road limit in **both** research entry paths. The earlier Stage 2 **paper-mode** path already did this: a fixed crosswalk cap is refuted as its root cause.

Controlled-signal 20 s reruns, same scene/seed, unchanged 3 s horizon:

| Limit | Mean speed before / after (m/s) | Maximum before/after ego speed difference |
|---|---:|---:|
| 80 km/h | 6.144973 / 6.144973 | 0 |
| 60 km/h | 6.144973 / 6.144973 | 0 |
| 30 km/h | 4.092245 / 4.092245 | 0 |

**The three profiles do not all differ.** 80 vs 60 remains identical (maximum speed difference 0); either versus 30 differs by up to **2.7747930142 m/s**. Initial speed is 7.263384 m/s. Across observed roots the maximum unconstrained 3 s reachable speed is 7.263384 + 2×3 = **13.263384 m/s**, below both higher caps. Those two cap sets cannot cut these reachable states; the 30 km/h cap can. Actual maximum executed speed is only 7.263384 m/s. This scene/horizon does not excite the two higher limits; no speed or horizon was increased to force separation.

The experimental zone at x=50–100 is queried, but these event-window runs start at x=380 and test the approach/crosswalk at x=420–450. They do not traverse the earlier experimental zone. This is a scene-coverage limitation.

![Static before/after profiles](static_profiles.png)

## 2b.2 Construction: plan-only before native execution

The corrected probe uses the **actual** selected ego: length 5.4864 m, width 2.1336 m, initial front-bumper x=100, y=−10.5, vx=7.263384, vy=0. Each plan-only case calls the planner directly with an RDF obstacle graph; it does not connect to SUMO. Other traffic is absent from the 37-case isolated matrix; a separate actual-background witness check follows.

Unchanged bounds and geometry:

| Quantity | Value / provenance |
|---|---|
| Horizon / integration | 30 × 0.1 s = 3 s |
| Longitudinal acceleration | [−4, 2] m/s², declared reconstruction |
| Lateral acceleration / velocity | [−2, 2] m/s² / [−3, 3] m/s, declared reconstructions |
| Longitudinal velocity | [0, 22.2222222222] m/s |
| Road | six 3 m lanes, y ∈ [−18, 0]; reference center y=−9 |
| Physical construction boxes | first [127,133]×[−10.5,−4.5]; second [175,181]×[−16.5,−10.5] m |
| Inflation, front-bumper reference | x upper expands by ego length; both lateral sides by width/2=1.0668 m; no extra margin |
| Inflated boxes | first [127,138.4864]×[−11.5668,−3.4332]; second [175,186.4864]×[−17.5668,−9.4332] m |
| Undisclosed objective choices | alpha=(1,1,1), beta=(0.1,0.3,1), merge threshold=0.25, all unchanged |

The two 6×6 m boxes follow the existing Fig. 9 reconstruction and rigid translation (+100,−9). The paper's conflicting construction dimensions remain unresolved without author files; no dimension was selected by matching an outcome.

`plan_only.json` contains all 37 cases, cell counts, reasons and trajectory states. Here “retained set” means backward **graph** terminal viability, not universal continuous viability.

| Initial speed | Distance before first inflated front | Retained set / DP / trajectory, first only | Same with both areas |
|---|---|---|---|
| 3 m/s | 10, 20, 27, 40 m | yes / yes / yes in all four | yes / yes / yes in all four |
| 7.263384 m/s | 10, 20, 27, 40 m | yes / yes / yes in all four | yes / yes / yes in all four |
| 12 m/s | 10 m | no / no / no; 0 retained cells | no / no / no; 0 retained cells |
| 12 m/s | 20, 27, 40 m | yes / yes / yes in all three | yes / yes / yes in all three |
| 7.263384 or 12 m/s, y=−13.5 | x=150, after first area | yes / yes / yes | yes / yes / yes |

All nine actual-start bound-sweep combinations also produce validated trajectories: ay magnitude ∈ {0.5,1,2} m/s² crossed with vy magnitude ∈ {1,2,3} m/s. These are feasible local plans, **not** nine successful evasions or arrivals. Total: **35/37 feasible**, two physically infeasible cases at 12 m/s, 10 m.

### Minimum lookahead: explicit maneuver definition

Independent LP probes ask for a monotone rightward center shift from −10.5 to −13.5 m with terminal vy=0 within 3 s, clearing the first inflated box continuously at its exact entry time. They preserve the same bounds; the witnesses are never executed in SUMO. Distances are bisection estimates/infima, not recommended operating margins.

| Initial speed | Minimum lookahead at fixed vx | Minimum with maximal legal grid-held braking |
|---|---:|---:|
| 3 m/s | 3.098582 m | 1.130000 m |
| 7.263384 m/s | 7.502064 m | 5.368462 m |
| 12 m/s | 12.394329 m | 10.260725 m |

All just-above-threshold witnesses passed the analytic continuous segment validator. `minimum_lookahead.json` records the full fixed-v sweep; `minimum_braking.json` records the braking witnesses. Braking controls are held per 0.1 s step, including a final reduced deceleration to stop without reversing. At 3 m/s this gives 1.13 m stopping distance, versus the continuous-switching ideal 1.125 m.

These are constrained lane-change subproblems, not a claim that every general multi-obstacle maneuver has those minima. For the actual 27 m start there is ample kinematic lookahead. For the failed 12 m/s, 10 m case: even −4 m/s² reaches x=127 after 1 s, while maximum rightward displacement by then is 1 m, less than the required 1.0668 m. It cannot stop in 10 m either (ideal stopping distance 18 m). Thus the failure there is physical, independent of SQP.

Sweep result: a settled 3 m shift within 3 s is infeasible for all tested ay≤1 combinations, and for ay=2 with vy≤1. Only ay=2 with vy=2 or 3 succeeds. With vy=2, the fixed-v thresholds are 3.100202 / 7.505985 / 12.400807 m for the three speeds. A null LP result is specific to the settled-shift requirement; it does not refute stopping or a multi-horizon maneuver.

### Actual-start selection and execution causes

With the actual parallel background vehicle's constant-velocity forecast included, the retained graph has **2,493 cells**. The independent safe rightward witness prefix exists in that graph and passes continuous collision validation. Its minimum matching cell-chain cost is **104.8869837094**, versus **40.4473596211** for the selected chain. The selected trajectory ends at x=122.290152, y=−9.235634, before the first obstacle front x=127. Therefore:

- “No safe lane-change geometry exists at the actual start” is **refuted**.
- Under this unchanged objective and finite horizon, the planner selects the cheaper path toward road center rather than the demonstrated safe rightward alternative. A locally safe stopping solution does not imply route completion. This comparison proves the ranking of these two paths, not the cost of every possible alternative.
- SUMO tracking adds a separate, measured mismatch. Every instrumented sample retains speed mode **31** and lane-change mode **512**. No command overrides either safety mode. SUMO reports maxSpeedLat **1 m/s** and lcAccelLat **1 m/s²**, versus planner magnitudes 3 and 2. They were not widened.

There are **47 issued** lateral commands, **253 suppressed by the existing 0.005 m deadband**, and 0 edge-suppressed commands. Of the issued commands, **38** leave more than 0.01 m offset after the next step. The first such discrepancy is t=0.6→0.7 s: requested −0.029703 m, realized −0.016642 m. At t=3.0→3.1 s: requested +0.743464 m, realized +0.070000 m, remaining **+0.673464 m**; the reported left lane-change state includes **“blocked by left leader.”** The parallel slow `ngsim_17` is present. This is actuator/safety limiting, not a missing TraCI call: the request was issued and modes remained unchanged. A next-step discrepancy is not proof the request could never be completed later, but replanning replaces requests while the obstruction persists. SUMO documents that [`changeSublane` respects configured safety constraints](https://sumo.dlr.de/docs/TraCI/Change_Vehicle_State.html#changesublane_0x15).

At 30 s, the ego is stopped at **x=125.6947859273, y=−9.4821994680**. Before/after x, y and speed profiles are identical. Mean speed 0.880704 m/s; planner feasible fraction 29/30; 0 collisions; 0 supported-rule violation samples; 0 arrivals. **The first avoidance and the two-lane-change Fig. 9 behavior remain unreproduced.** Neither objective ranking nor plant/model mismatch was hidden by changing bounds or safety modes.

### Does the second area matter?

At the pre-first-area grid, adding the second area changes none of the 12 selected trajectories/feasibility outcomes: it is beyond the 3 s horizon. At x=150, y=−13.5, vx=7.263384, it reduces retained cells 2345→2187 but leaves the selected trajectory identical. At vx=12, it reduces retained cells **2450→1381** and changes terminal (x,y) from **(186.800776,−8.95)** to **(181.5,−8.122667)**; both solve. The second obstacle is operational, but the actual closed loop never reaches it.

An independent analytic two-area point-mass witness clears both inflated static boxes in **12.1 s**, ending x=187.8869464, y=−9, within unchanged bounds. This proves existence for that static geometry, **not** successful multi-horizon KARS selection, long-horizon moving-traffic safety, SUMO execution or reproduced behavior. It is stored separately and is never replayed.

![Construction selection and actuator profiles](construction_profiles.png)

## 2b.3 Reconstructed V2V/IoT braking broadcast

Added RDF `BrakingIntent`, linked to the lead vehicle, with onset time, planned deceleration, duration, publication time and a reconstruction flag. SPARQL extracts those facts into the actor forecast, in the same knowledge-driven path used for scheduled events. This message protocol and its forecast assumptions are **reconstructions; the paper does not specify them**.

The broadcast uses the existing onset condition, configured comfortable braking **2 m/s²**, and the existing **2 s** braking-event duration. Forecast: hold the current observed speed until onset, brake with the broadcast deceleration/duration without reversing, then hold the residual speed. Future recovery acceleration is unknown. The actual IDM/MOBIL/SUMO event is unchanged in both arms. Measured first lead deceleration is onset+0.1 s (1.1/2.1/3.1/4.1 s); measured minimum acceleration is −2.000000 m/s². Before onset, the real lead can accelerate under IDM; refreshed forecasts remain an intent model, not a promise of exact future motion.

Accelerating occupancy restrictions now carry acceleration through SPARQL, quadratic translation and relative-motion continuous validation. An independent test rejects a collision occurring between otherwise separated endpoints. Another test mutates only the RDF planned deceleration and observes changed extracted occupancy positions. Forecast geometry is operational, rather than display metadata.

The “RS-style” arm here is precisely the requested **same-planner no-broadcast ablation**, with observed constant-velocity vehicle forecasts. It is not asserted to be the authors' independent RS baseline. Both arms use seed 1211, the same initial scene, identical events and safety settings; duration 12 s, 60 steps×0.1 s=6 s horizon. Every paired ego x/y/speed array and every selected trajectory array is identical.

| Onset | Mean ego speed, no intent / intent (m/s) | Max paired speed delta | First-plan minimum forecast lead clearance | First corridor area, no intent / intent |
|---|---:|---:|---:|---:|
| 1 s | 5.805979 / 5.805979 | 0 | 18.638427 m | 10847.493096 / 10654.493096 |
| 2 s | 5.856897 / 5.856897 | 0 | 22.638427 m | 10847.493096 / 10847.493096 |
| 3 s | 5.877722 / 5.877722 | 0 | 26.638427 m | 10847.493096 / 10847.493096 |
| 4 s | 5.884142 / 5.884142 | 0 | 29.513600 m | 10847.493096 / 10847.493096 |

Clearance is lead rear minus ego front under the broadcast forecast, sampled along the selected trajectory; the same minima hold over all recorded replans. It is not a robust uncertainty bound. Initial front-to-front gap is 35 m. The broadcast removes reachable alternatives in the earliest condition, but the selected trajectories already remain clear of its occupancy. They still show no advance lane change. The missing intent feed was confirmed and fixed; **a measured anticipation benefit is absent in this scene**, and missing intent alone does not explain the selected-path behavior. All eight runs have planner feasible fraction 1, 0 collisions, 0 supported-rule violations, and no arrival within the 12 s window. All no-intent profiles exactly match Stage 2.

![Paired braking profiles](lead_profiles.png)

## Tests, provenance and implementation record

Fresh full Python suite: **258 passed**, 25 warnings, **82.37 s**; fresh JavaScript suite: **90 passed**, 0 failed. The eight new Stage 2b regression cases initially measured **5 failures / 3 passes**, then all eight passed. The full suite includes the independent Fig. 5b LP comparison and existing safety/solver checks. Warnings include rdflib deprecations and an SLSQP intermediate clipping warning; final acceptance still uses independent feasibility/optimality and continuous safety checks.

Twelve final event-window conditions were measured (3 static, 1 construction, 8 paired lead). Every final input hash for routes/environment/network/config/ontology matches its manifest; core source hashes remain unchanged throughout those measurements. NGSIM source hash verification and initial-scene identities are in each manifest. The earlier source extraction was rechecked against the local raw `export.csv`; this is not the authors' processed subset. Full run data remain under `outputs/stage2b_20261103`; compact measured profiles, witnesses and test logs are archived beside this report. `summary.json` contains values, source hashes and evidence hashes.

Corrections retained in the audit trail:

1. The first isolated construction probe accidentally used a surrogate 13 m×2.13 m ego. Those preliminary geometry results are superseded, retained under `plan_before`, and excluded here. Its speed-set measurements do not depend on ego dimensions and remain the valid before-cap record. All reported construction results use the actual 5.4864 m×2.1336 m ego.
2. The first native harness smoke omitted construction length/width keys and failed before simulation; its error is retained. The runner was fixed before final runs.
3. The first full harness invocation omitted the nested `experiment.paper_scenario` flag. Static traffic lights consequently followed the default cycle. Those static results are preserved but excluded. Corrected static and construction runs use controlled signals; construction's ego profile was identical in both invocations. Lead event control does not depend on that nested flag. The runner now sets both flags and avoids regenerating a shared network in each worker.
4. Event windows are explicitly not arrival trials. Zero recorded collisions is not proof of universal safety or successful reproduction. No outcome was replaced on the basis of success, and no failed case was omitted from the plan-only matrix.

Changed core files: `kars/research/intent.py`, `actuation.py`, `knowledge.py`, `restrictions.py`, `trajectory.py`, `sumo.py`; `knowledge_graph/ontology/research.ttl`; `tests/test_research_stage2b.py`. Added diagnostic tools: `tools/probes/stage2b_probes.py`, `stage2b_graph_witness.py`, `stage2b_minimum.py`, `stage2b_run.py`, `stage2b_report.py`. Existing user files, the research ZIP and original map edits were preserved. The point-mass dynamics, cost weights, merge threshold, geometry size, safety modes and default horizons were not retuned.

Re-run with a **new output directory** to preserve the evidence:

```powershell
python tools/probes/stage2b_probes.py --output outputs/stage2b_repeat/plan
python tools/probes/stage2b_minimum.py
python tools/probes/stage2b_graph_witness.py
python tools/campaigns/stage2b_run.py --output outputs/stage2b_repeat/runs --workers 3
python -m pytest -q
node --test tests/*.test.mjs
```

The witness/minimum/report tools currently use the explicit dated evidence paths in their source; they regenerate analysis artifacts rather than live vehicle motion. The native runner accepts a new root and preserves source-matched checkpoints. Each measurement records its invocation and input/source identities.

Reference: supplied Chen et al. IEEE IoT-J paper, Figs. 5b and 7–9; local PDF SHA-256 `188a8a57215f995cba829d81955bac046f726791352967df4596c0d29d6d5d50`. Only the paper is available. Author parameter files, processed scenes and baseline implementations remain unavailable. **Exact numerical reproduction is not claimed.**
