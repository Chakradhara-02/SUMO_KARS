> **Historical checkpoint.** Claims and measurements below belong to their recorded source. See the [current ledger](docs/reproduction_20261103/LEDGER.md) and [Stage 2c closeout](docs/reproduction_20261103/stage2c/STAGE2C.md) for the current solver and run status. Do not treat earlier coverage scores as reproduction accuracy.

# Which paper equations does this implementation use?

Current scenario checkpoint: [Stage 2 reconstruction report](docs/reproduction_20261103/stage2/STAGE2.md),
evaluated with explicit static/construction behavior failures. Solver checkpoint:
[Stage 1 reconstruction report](docs/reproduction_20261102/STAGE1.md).
That measured report supersedes the earlier corridor/solver limitations below:
branching candidates, switchable corridor revision, an optional viability
prepass, and independently checked SQP/QP solves are now implemented. The
equation table describes usage, not exact author equivalence. Stages 3-6 and
matched multi-trial experiment results remain pending; the earlier source line numbers
refer to the original formula-verification checkpoint.

Scope: the experimental **research** algorithm on research-reproduction. City/legacy `kars`, `rs` and `astar` have different models; this table does not certify them. Select `--algorithm research` to execute this pipeline.

**Before this fix: not all 31 equations were fully wired.** Most numerical equations already ran, but several ontology classes had incomplete instance relationships, only the prose reading of Eq. 29 was available, initial-set support was singleton-only, and trial success percentages were not aggregated. The changes below address those executable gaps without fabricating missing map data or author parameters.

NATIVE means the research pipeline executes the formula when the corresponding observation/rule exists. API means implemented and tested but not used in the default map/controller mode. DECLARED READING means the paper leaves an ambiguity; it is not an exact-author-equivalence claim.

| Eq. | Meaning | Actual use | Executable code: function: line | Scope / remaining difference |
|---|---|---|---|---|
| 1 | Vehicle position and speed | NATIVE | `kars/research/knowledge.py:ResearchKnowledge.add_vehicle:149` | Observed vehicles including ego have typed Position/Speed. Predicted occupancy is a separate class, not an incomplete Vehicle. |
| 2 | Lane connectivity union | NATIVE | `kars/research/knowledge.py:ResearchKnowledge.connect_lanes:84` | SUMO next/previous and left/right lane links; union requires at least one relationship, not all four. |
| 3 | Lane slice, width and marking | NATIVE | `kars/research/knowledge.py:ResearchKnowledge.add_lane_slice:77` | Explicit inverse slice relation and real width; map-inferred boundary marking has unknown paint type and is not treated as solid. |
| 4 | Stop-area subclasses | NATIVE + CONDITIONAL | `kars/research/knowledge.py:ResearchKnowledge.add_stop_area:127` | Signals are used natively. StopSign/Yield APIs and release tests work; current map has no such signs. Clearance/dwell policy is not specified by this class union. |
| 5 | Walkway adjacency | API / NOT IN DEFAULT MAP | `kars/research/knowledge.py:ResearchKnowledge.add_walkway:102` | Typed lane relationship and spatial prohibition tested. No walkway geometry exists in supplied road.net.xml; native sidewalks are not invented. |
| 6 | At most two walkway links | NATIVE + CONDITIONAL | `kars/research/knowledge.py:ResearchKnowledge.add_crossing:107` | Existing synthetic crosswalk advisory is a PedCrossing. Two-endpoint examples and incremental cardinality rejection tested; native endpoints unknown, zero asserted. The formula says <=2, not exactly 2. |
| 7 | Intersection lane/controller | NATIVE | `kars/research/knowledge.py:ResearchKnowledge.add_intersection:118` | Known SUMO junction, incoming lanes and controller links are loaded. |
| 8 | Typed signal color relations | NATIVE | `kars/research/knowledge.py:ResearchKnowledge.add_signal:186` | Current/future values are TrafficLightColor resources. Phase color/time changes affect SPARQL restrictions. Legacy literal phase edits remain accepted for compatibility. |
| 9 | Construction/accident nominal | NATIVE WHEN PRESENT | `kars/research/knowledge.py:ResearchKnowledge.add_obstacle:169` | hasType links named resources, not strings; blockage type also drives the operational category. |
| 10 | Integer source speed limit | NATIVE / DIAGNOSTIC | `kars/research/knowledge.py:ResearchKnowledge.add_speed_zone:135` | Integer legal source values retain explicit m/s or km/h units and convert to SI. Unknown fractional-SI source stays exact and is flagged, never rounded to make the axiom pass. |
| 11 | Four-state A/B transition | NATIVE | `kars/research/dynamics.py:PointMassModel.step:93` | z=(x,vx,y,vy), u=(ax,ay), exact zero-order-hold A/B; independent ODE checks. SUMO tracking is distinct from this prediction model. |
| 12 | Velocity intervals | NATIVE | `kars/research/dynamics.py:StateBounds.contains:67` | Enforced during online projection and trajectory solve; do not clip zero-state offline sets before Eq. 15. |
| 13 | Acceleration intervals | NATIVE | `kars/research/dynamics.py:InputBounds.contains:49` | Independent longitudinal/lateral control bounds in reachability and the joint trajectory solve. |
| 14 | Initial-set reachable family | NATIVE SINGLETON + BOX API | `kars/research/reachability.py:InputEffectSet.project_initial_box:60` | Native observations use P={z0}. Box-P API is exact for discrete Eq. 11 with per-step constant inputs, tested against 256 corners. Arbitrary intra-step controls, nonconvex P and uncertain-root graph control are not implemented. |
| 15 | Free evolution plus input set | NATIVE | `kars/research/reachability.py:OfflineReachability.project:221` | Translate cached zero-state polygons by free evolution. input_effect/project_initial_box provide independent zonotope support checks; no online offline-set rebuild. |
| 16 | Offline position projection | NATIVE | `kars/research/reachability.py:_partition:90` | Whole offline axial hull position extents select the grid strips; velocity is retained for subsequent propagation. |
| 17 | Offline forward recursion | NATIVE | `kars/research/reachability.py:advance_axis:37` | Propagate position AND velocity with A/B. Interpreting Pk as position only and discarding velocity would violate Eq. 11; full-state reading is explicit. |
| 18 | Sub-RS position extraction | NATIVE | `kars/research/reachability.py:SubReachableSet.position:143` | Four-state cells expose spatial Point/LineString/rectangle projections used by restriction and corridor operations. |
| 19 | Stored pairwise T | NATIVE / CELL ABSTRACTION | `kars/research/reachability.py:_axis_offline:104` | Axial polygon image-intersection relations form factored 4D T; cache is required. Pairwise links are existential, not compatible-history certificates. |
| 20 | Spatial prohibition | NATIVE | `kars/research/restrictions.py:forbidden:5` | Geometric intersection, prohibited speed intervals and active time membership; cap is legal at its exact value, temporal intervals are half-open. Conservative whole-cell rejection is declared. |
| 21 | Spatial + speed prohibition | NATIVE | `kars/research/restrictions.py:forbidden:5` | Geometric intersection, prohibited speed intervals and active time membership; cap is legal at its exact value, temporal intervals are half-open. Conservative whole-cell rejection is declared. |
| 22 | Spatial + time prohibition | NATIVE | `kars/research/restrictions.py:forbidden:5` | Geometric intersection, prohibited speed intervals and active time membership; cap is legal at its exact value, temporal intervals are half-open. Conservative whole-cell rejection is declared. |
| 23 | Spatial + time + speed prohibition | NATIVE | `kars/research/restrictions.py:forbidden:5` | Geometric intersection, prohibited speed intervals and active time membership; cap is legal at its exact value, temporal intervals are half-open. Conservative whole-cell rejection is declared. |
| 24 | Boolean mask filtering | NATIVE | `kars/research/adjustment.py:adjust_reachable_set:22` | Explicit per-kind masks: r AND NOT(OR prohibitions). |
| 25 | Boolean T propagation | NATIVE / GRAPH ONLY | `kars/research/adjustment.py:adjust_reachable_set:22` | Sparse Boolean forward propagation and backward terminal graph viability. The confirmed continuous-state counterexample is NOT fixed by these graph operations. |
| 26 | Sum of physical areas | NATIVE | `kars/research/corridors.py:DrivingCorridor.score:22` | Sum actual 2D areas of the candidate corridor components, not sample counts. Candidate extraction uses temporal component chains; not every possible branching union is enumerated. |
| 27 | Three-term sub-corridor cost | NATIVE / DECLARED READING | `kars/research/costs.py:cost_terms:29` | f1 centroid distance to centreline; f2 cell longitudinal span / whole-layer span (not route progress); f3 Euclidean velocity-centroid difference. Author alpha/norm choices are unrecovered. |
| 28 | Minimum accumulated DP cost | NATIVE | `kars/research/search.py:dynamic_programming:87` | Exact DAG recurrence on supplied graph, checked against exhaustive cases. Joint-prefix refinement is additional and resource-budgeted, not an unrestricted global proof. |
| 29 | Quadratic position objective | NATIVE / TWO READINGS | `kars/research/trajectory.py:optimize_trajectory:112` | three_weights uses beta3 for reference (prose); printed_beta2 uses beta2 twice literally. Config selects the reading explicitly. U/J interpreted as vectors with sums of squares; weights and exact author solver are unknown. |
| 30 | Second position difference / dt^2 | NATIVE | `kars/research/trajectory.py:finite_differences:43` | Used in the SQP affine-control form; cubic-position and independently calculated objective tests verify scaling. |
| 31 | Third position difference / dt^3 | NATIVE | `kars/research/trajectory.py:finite_differences:43` | Uses p[k-3], documenting the printed index inconsistency. This is planned-position jerk, distinct from measured acceleration-difference jerk in metrics. |

## What was fixed

- Eq. 1: observed actors, including ego, have typed position/speed facts. Forecast rectangles are VehicleOccupancy objects, so they no longer falsely assert incomplete Vehicle definitions.
- Eq. 2-3: map lane connectivity and inverse slice/width/marking relationships are constructed. Inferred boundary metadata is labeled unknown paint type and creates no solid-line prohibition.
- Eq. 4-6: stop/yield areas, walkway adjacency, crosswalk endpoint cardinality and crosswalk speed-zone links have executable APIs. Stop/yield clearance is explicit input; no undocumented yield-gap or dwell-time policy is invented. Current road map has no walkway or stop/yield sign geometry to load natively.
- Eq. 7-9: intersection/controller links, typed current/future colors and nominal Construction/Accident resources now match the supported definitions. These are scene facts, not just class-name declarations.
- Eq. 10: 80 km/h is stored as integer 80 with unit km/h, then converted to 22.222... m/s for motion. A fractional SI limit without a known integer source remains exact and is reported by the instance validator, never rounded.
- Eq. 14: exact zonotope support for a four-state initial box P was added. Native control still uses the measured singleton, so arbitrary uncertain-root/nonconvex-set graph control is not claimed.
- Eq. 29: `trajectory_objective_reading: three_weights` is the declared default; `printed_beta2` executes the literal repeated-beta2 expression. Neither option recovers the authors' unknown numeric weights. Eq. 31 uses the conventional p[k-3] index explicitly.
- Unnumbered metrics: mean speed, acceleration RMS and peak measured jerk now have one tested implementation, using actual observation timestamps. Experiment aggregation emits actual-trial success percentages and excludes blocked conditions from denominators.

## Formula-to-code meaning in plain language

1-10 define the objects/relationships and supported validation rules, rather than computing a path. The OWL declarations are loaded, builders create explicit witnesses, and SPARQL derives supported prohibitions. `ontology_validation.validate_instances` is a closed-world check of those witnesses, **not a general OWL-DL inference engine**. Zero observed instances means not applicable/unknown, not proof that the corresponding real-world infrastructure does not exist.

11-13 say how acceleration changes x/vx/y/vy and what inputs/speeds are permitted. 14-19 construct possible future states from those inputs and the initial condition. Propagation retains velocity; literally throwing velocity away at Qp would contradict Eq. 11. 20-25 remove rule-violating cells and propagate Boolean graph availability. 26 ranks physical space; 27-28 choose a low-cost connected cell chain; 29-31 optimize positions inside its geometric bounds using acceleration, jerk and reference error.

The objective actually evaluated is `beta1*sum(D2(p)^2) + beta2*sum(D3(p)^2) + beta_reference*sum((p-pm)^2)`, where D2 divides by dt^2 and D3 divides by dt^3. beta_reference is beta3 in prose mode or beta2 in printed mode. The additional lateral tie-break holds longitudinal controls fixed. All coefficients are reconstruction inputs, not recovered author values.

Speed limits and signal constraints are prohibited sets (e.g. speed > cap); the exact cap is legal. Position/velocity projection and conservative grid rejection are abstractions. The Eq. 25 backward graph test does **not** prove continuous viability of every point in a cell: the previously identified 467-cell default-resolution counterexample remains. Selected trajectories still receive joint dynamics and continuous-segment validation.

## Executed checks

- All 10 ontology definitions have nonempty valid explicit instances in the constructed example: {'1': 2, '2': 2, '3': 2, '4': 4, '5': 2, '6': 1, '7': 1, '8': 1, '9': 2, '10': 1}. This is a verification example, not a claimed author map.
- Eq. 14 box-P oracle: 256 independently enumerated initial/control corners, 40 support directions; max error 2.664535259100376e-15.
- Eq. 15 singleton superposition error: 7.105427357601002e-15.
- Eq. 27 hand case: (f1,f2,f3)=(3,.25,1), alpha=(2,4,3), cost=10. Eq. 28 tests compare DP to exhaustive feasible small-graph chains.
- Eq. 29 hand case p=(0,1,4,9), dt=1, pm=0, beta=(1,2,5): prose cost=498; printed-beta2 cost=204. Both optimizer readings are tested and recorded in native manifests.
- Eq. 30-31 independent cubic polynomial: second differences give analytic 6t, third differences give constant 6. Unknown author weights and typo interpretation remain explicit.
- Metrics example v=(2,4,6), a=(1,-2,2), t=(0,.2,.5): mean=4, RMS=sqrt(3), peak measured jerk=15. Success flags (1,1,0) give 66.666...%; blocked-only/no-trial denominator is undefined (null), not a fabricated 0%.

Full test results are in docs/formula_verification/pytest.xml. Numerical results, actual native mode runs and precise source references are in docs/formula_verification/equations.json. Each native run additionally saves ontology_instances.json; its per-equation counts show what was actually observed. Native checks use short six-step .2 s fixtures, not the paper's full campaigns.

## What remains unused, conditional or unverified

- No full OWL-DL classifier, arbitrary nonconvex initial-set engine, or uncertain-root closed-loop controller is implemented. Reachability uses discrete Eq. 11 with zero-order-hold control; it does not claim all arbitrary intra-step continuous input functions in the most general reading of Eq. 14.
- The supplied default road has no known walkway geometries or stop/yield signs; those rules have tested APIs rather than invented native objects. Crosswalk endpoints are unobserved; Eq. 6 permits zero asserted endpoints.
- Alpha/beta author values, merge threshold, exact initial scenes/maps and the duplicated large construction dimension remain unresolved. Existing baseline/campaign limitations and SQP failure evidence are not erased by adding formula support.
- Global continuous viability of every retained state is still false in the recorded counterexample. Real-time performance and independent baseline/paper-table agreement remain unverified.
- Previous performance/equivalence measurements are snapshots of commit e1de06f; new semantic facts, unit handling and metric timestamp corrections are a subsequent formula-correction checkpoint.

## Run it

```powershell
python main.py setup --algorithm research
python main.py run --scenario static --algorithm research --duration 2 --no-plots
python tools/audit_formula_usage.py --native --scene outputs/ngsim_multivehicle/selected_window
python -m pytest -q
```

Omit --scene if the locally extracted NGSIM window is unavailable; that produces a labeled synthetic native fixture. The reference dataset mode remains NGSIM-derived initial scenes with IDM/MOBIL background vehicles, never trajectory replay.

Source: supplied Chen et al. paper, DOI 10.1109/JIOT.2025.3613790, and the user's 1-31 formula list. Descriptions above are implementation analysis; code/tests, not class-name presence alone, support the stated use.
