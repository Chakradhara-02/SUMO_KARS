# Stage 1 checkpoint: KARS reconstruction

Date: 2026-11-02. Branch: research-reproduction. Planning fixture seed: 1211.

**This is a faithful reconstruction effort with documented deviations, not exact reproduction.** Only the supplied IEEE paper is available. Stage 2 has not started; this report is the requested Stage 1 stop.

## Status by stage

| Stage | Status |
|---|---|
| stage0 | verified/fixed; aggregation deferred to Stage 4; campaign occurrence counts pending |
| stage1 | implemented and verified with limitations below |
| stage2 | not started: explicit Stage 1 stop |
| stage3 | not started |
| stage4 | not started |
| stage5 | not started |
| stage6 | not started |

## Stage 0 findings

See STAGE0.md and stage0.json for the freshly printed before/after speed restrictions and route-derived condition timeouts. The original default emergency_relax_infrastructure was already false. Every reproduction campaign now forces it false. It is still an explicit engineering option outside the campaign harness; it is not presented as a paper feature.

Across these 11 instrumented Stage 1 planning fixtures the recorded would-trigger count was 0. This is not a campaign frequency estimate. Pooled aggregation, confidence intervals, clearance and planning percentiles remain Stage 4 work.

## Before diagnosis: all nine construction failures

The baseline was rerun in this session against the frozen original research sources. The source hashes and exact source root are recorded in the command metadata. Its initial scene comes from the saved NGSIM-derived initial snapshot used by the profiler; it is not a new raw-dataset ingestion and is not trajectory replay.

| Fixture | DP chain | Initial-chain LP | Witness-chain LP | Witness SQP status | Max linear violation | Final class |
|---|---|---|---|---|---:|---|
| construction_6_3 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_6_4.5 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_6_6 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_8_3 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_8_4.5 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_8_6 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_10_3 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_10_4.5 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |
| construction_10_6 | True | False | True | 8 | 8.27e-13 | c: solver/formulation defect |

Each initial pairwise-DP chain failed the joint-history LP (class b: bounds inconsistent with dynamics). The existing continuous-witness fallback then found a different chain with an LP-feasible history, but its SLSQP solve returned a non-success line-search status (class c: solver/formulation defect). The final failure of each fixture was therefore a solver defect after a compatible chain had been found, not proof of globally infeasible geometry. No linear constraint exceeded the recorded 1e-7 violation threshold at those failed SQP endpoints, and the recorded input-bound violations were zero. The complete LP initial guesses, both optimization attempts, solver messages, objectives, violated-constraint lists, residuals and per-call times are in solver_diagnosis_before.json. Original input geometries/restrictions and all warm-start vectors are also retained in the generated inputs.json artifacts for exact replay.

## Implemented changes

- Fig. 5b corridor revision: switchable exact axial forward/backward propagation of position/velocity polygons along rectangular layers, followed by position-range projection. Independent full-horizon min/max LP tests verify the ranges. The paper does not specify this algorithm, so it is explicitly a reconstruction. The original midpoint reference is retained; revision does not change the objective or expand layer bounds.
- LP-feasible warm starts remain. Longitudinal and lateral control variables are solved separately under the same independent Eq. 11 dynamics. The primary objective remains Eq. 29 with the already declared weights/readings.
- SLSQP is checked using a convex linearization gap and a Lagrangian dual lower bound from an independent LP. A success flag is insufficient. OSQP solves the same convex quadratic formulation when requested or used as a fallback. A nearest-polytope LP may recover a numerically feasible QP point; the original objective is re-certified afterward. No control clipping, collision relaxation, or rule removal is used to accept plans.
- When lateral corridor centers have an admissible zero-error solution, direct least squares realizes the known zero lower bound and removes tiny arbitrary lateral-velocity oscillations. This is an engineering tie-break, separate from the paper's longitudinal objective.
- Optional bounds viability prepass removes provably impossible state portions using outer axial suffix sets and then prunes disconnected nodes. It can retain false positives because it convexifies disjoint layer envelopes. Exact Cartesian suffix unions are separately selectable and budgeted; exhausting the budget returns an explicit failure, not a partial certificate.
- Corridor candidate extraction retains branching connected area DAGs as illustrated in Fig. 5. Eq. 28 subsequently selects a chain. Maximal connected components are a documented reconstruction choice; the authors do not specify a grouping algorithm.
- Moving occupancies retain queried velocity/reference-time facts. Continuous validation uses relative motion rather than freezing an actor inside a time window. This certifies the constant-velocity prediction model, not arbitrary future IDM/MOBIL maneuvers.
- Vectorized restriction bounds preserve the exact geometric predicate for nonrectangular regions. Factored edge generation and immutable control-convolution caches avoid repeated work. Independent scalar mask/graph oracles pass. A full performance/plan-equivalence audit remains Stage 6; the solver fixes below are deliberate behavior changes.

## Solver comparison on identical original corridor inputs

Construction failure count: **9/9 before; 0/9 after** in the integrated planner. These are planning-horizon fixtures, not completed driving trials.

The solver replay contains 66 combinations: the saved construction and previously passing snapshots, revision off/on, and SLSQP/OSQP/hybrid. It uses each original saved corridor, initial state and restriction set, so the solver comparison is not confounded by the new corridor candidate grouping.

| Fixture, revision on | SLSQP accepted | SQP total ms | SQP objective | OSQP accepted | QP total ms | QP objective |
|---|---|---:|---:|---|---:|---:|
| construction_6_3 | True | 46.905 | 386.9060893 | True | 434.265 | 386.9060893 |
| construction_6_4.5 | True | 46.570 | 386.9060893 | True | 489.098 | 386.9060893 |
| construction_6_6 | True | 40.494 | 386.9060893 | True | 429.230 | 386.9060893 |
| construction_8_3 | True | 44.078 | 386.9060893 | True | 445.078 | 386.9060893 |
| construction_8_4.5 | True | 40.353 | 386.9060893 | True | 423.706 | 386.9060893 |
| construction_8_6 | True | 43.133 | 386.9060893 | True | 433.094 | 386.9060893 |
| construction_10_3 | True | 43.490 | 386.9060893 | True | 431.454 | 386.9060893 |
| construction_10_4.5 | True | 39.782 | 386.9060893 | True | 441.730 | 386.9060893 |
| construction_10_6 | True | 43.349 | 386.9060893 | True | 452.034 | 386.9060893 |
| passing_snapshot_30 | False | 27.889 | not accepted | True | 39.354 | 1.222489339 |
| passing_snapshot_60 | False | 122.261 | not accepted | True | 81.301 | 107.3333295 |

Largest accepted construction objective difference between the two solvers, with revision on: **2.20569518206e-09**. Times above include trajectory formulation, warm-start LP, solving, certification, lateral tie-break and continuous geometry validation; raw SQP/QP call times are separately recorded in the JSON diagnostics. They are not a campaign runtime or a pure implementation-performance benchmark.

### Remaining standalone SQP rejections

- passing_snapshot_30, revision=False, solver=slsqp: Quadratic optimality verification failed: Optimization terminated successfully.
- passing_snapshot_30, revision=True, solver=slsqp: Quadratic optimality verification failed: Optimization terminated successfully.
- passing_snapshot_60, revision=True, solver=slsqp: Quadratic optimality verification failed: Optimization terminated successfully.

These rejections are retained as failures rather than accepted on the basis of a solver success flag. The hybrid and direct QP results are reported separately; solver_comparison.json includes every combination, including failures.

### Previously passing trajectories

Bitwise equality is not claimed across the solver repair. The following comparisons deliberately expose numerical differences and the corrected lateral tie-break. Bounds/collision/rule checks remain unchanged; weights were not tuned. These differences belong to the documented solver behavior fix, not a claim of plan-identical performance optimization.

| Passing snapshot | Hybrid revision off: max state delta | Hybrid revision on: max state delta |
|---|---:|---:|
| passing_snapshot_30 | 0.0209407816819 | 0.0209407816819 |
| passing_snapshot_60 | 0.00836499675023 | 0.00836499675023 |

The delta combines x/vx/y/vy components in their respective SI units; the raw vectors are saved in input artifacts. It is a diagnostic maximum, not a physical distance or safety margin.

## Verification probes

- Superposition support error: 7.1054273576e-15, recomputed from the independent oracle.
- Semantic-only mutations: 4/4 changed extracted constraints and required plan feasibility.
- Original default-resolution counterexample: 467 retained cells, continuation LP status 2; minimum terminal x=108.79527560000001 m versus legal maximum 108.5 m.
- Bounds prepass: 61 original cells removed; 255 tightened before final graph pruning; 406 remain. The bad state's matching set is []. Measured time: 408.763 ms.
- Exact suffix mode under the recorded budget: {'completed': False, 'reason': 'Continuous viability time budget exceeded', 'elapsed_ms': 1020.1834000181407}. This is a measured resource limitation, not a successful all-states certificate.
- Moving-occupancy isolated probe: validator acceptance changed from True to False; independently computed overlap=2.49999999999e-06 m² at t=0.03 s. This does not assert a full planner collision in the old code.

## Defaults and switches

The already declared alpha/beta/merge/motion defaults were retained. No value was tuned against a published result. The new algorithm switches and numerical choices are reconstruction choices, not recovered author parameters:

```yaml
corridor_revision: true
continuous_viability: false
continuous_viability_mode: bounds  # or exact, explicitly budgeted
trajectory_solver: hybrid       # or slsqp / osqp
emergency_relax_infrastructure: false
```

Turning continuous_viability off preserves the original Boolean graph filtering mode; it does not restore the old failing optimizer. The numerical certificate and feasibility tolerances are declared in quadratic.py. Existing model input/state and geometry validators still decide acceptance. Stage 3 will inventory and sweep parameters; Stage 4 will add condition/method aggregation and confidence intervals.

## Tests and provenance

Full Python suite: **241 passed**, zero failures/errors/skips, recorded suite time 167.259 seconds. Research tests: 145; other tests: 96. JavaScript: **90 passed**. Warnings include RDFLib serialization deprecations and an SLSQP internal iterate-bound warning; neither was hidden nor used to waive final feasibility.

Commands used, with BLAS/OMP threads fixed to 1 and PYTHONHASHSEED=0:

```powershell
$env:OPENBLAS_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
$env:PYTHONHASHSEED="0"
python tools/probes/stage1_verify.py --source-root outputs/zip_accuracy_audit_20261031/project --output outputs/reproduction_fix_20261102/diagnosis_before
python tools/probes/stage1_verify.py --output outputs/reproduction_fix_20261102/diagnosis_after
python tools/probes/stage1_verify.py --phase compare --inputs outputs/reproduction_fix_20261102/diagnosis_before/inputs.json --output outputs/reproduction_fix_20261102/solver_comparison
python tools/probes/stage1_probes.py --source-root outputs/zip_accuracy_audit_20261031/project --output outputs/reproduction_fix_20261102/probes_before.json
python tools/probes/stage1_probes.py --output outputs/reproduction_fix_20261102/probes_after.json
python -m pytest -q --junitxml=outputs/reproduction_fix_20261102/pytest.xml
node --test tests/*.test.mjs > outputs/reproduction_js_tests.log 2>&1
python tools/reports/report_stage1.py
```

The original audit sandbox is local generated material. On a clean checkout, reconstruct that source tree from the original Git revision before rerunning the baseline, then pass its new path:

```powershell
git archive --format=zip --output=outputs/stage1_baseline.zip 00c067d
Expand-Archive -LiteralPath outputs/stage1_baseline.zip -DestinationPath outputs/stage1_baseline
python tools/probes/stage1_verify.py --source-root outputs/stage1_baseline --output outputs/stage1/before
```

These clean-checkout baseline commands are documented reconstruction instructions, not a claim that the Stage 6 fresh-venv acceptance was performed. Current evidence records exact source paths and source hashes for the runs actually executed.

## Files changed

- Stage 0: research_config.yaml, kars/research/sumo.py, planner.py, experiments.py; tools/campaigns/research_experiments.py; tests/test_research_campaign_guards.py; stage checkpoint evidence.
- Stage 1 mathematics: kars/research/trajectory.py, quadratic.py, viability.py, corridors.py, planner.py; research_config.yaml; requirements.txt.
- Occupancy and equivalent graph operations: kars/research/knowledge.py, restrictions.py, adjustment.py, reachability.py, sumo.py.
- Reproducibility and verification: tools/probes/profile_research.py, stage1_verify.py, stage1_probes.py, report_stage1.py; tests/test_research_revision.py, test_research_stage1.py, test_research_moving.py, test_research_corridors.py; docs/reproduction_20261102/.

The city demo, legacy planner implementations and user changes to the SUMO network header/startup files were not edited. The uploaded research.zip was not overwritten.

## Still unreproduced

Stages 2-6 remain pending: full static/semidynamic/dynamic behavior, pedestrian rule exercise, unspecified-parameter sweeps, independent matched baselines, condition/method confidence intervals and clearance, resumed headless campaigns, published-versus-measured Tables I-IV, clean-environment acceptance and a complete claim audit. No published-versus-measured pass-rate or confidence-interval table is invented from these short planning fixtures.

The current raw NGSIM file has a provenance mismatch reported by the previous audit; it was not silently relabeled or bypassed. Stage 1 uses the fixed initial snapshot for solver comparison. Reference traffic mode remains NGSIM-derived initial scenes plus IDM/MOBIL background evolution, never recorded-trajectory replay.

Only the IEEE paper is available. Unknown author coefficients, exact scene subset/map/processing, baseline versions and the ambiguous large construction dimensions prevent an exact-author-equivalence claim even after all reconstruction stages are completed.

**STOP: Stage 1 checkpoint. No Stage 2 campaign was started.**
