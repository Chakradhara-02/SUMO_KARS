> **Historical checkpoint.** Claims and measurements below belong to their recorded source. See the [current ledger](../reproduction_20261103/LEDGER.md) and [Stage 2c closeout](../reproduction_20261103/stage2c/STAGE2C.md) for the current solver and run status. Do not treat earlier coverage scores as reproduction accuracy.

# Mathematical validation ledger

## Latest formula-use correction checkpoint

All **217 Python tests pass** (24 RDFLib deprecation warnings, 74.66 s), and
all **90 JavaScript tests pass**. The 16 new formula tests cover explicit
instances for Eq. 1-10, source units, stop/yield behavior, exact box-P support,
both Eq. 29 readings and native execution, and measured/aggregate metrics.
See KARS_FORMULA_USAGE.md and docs/formula_verification/pytest.xml.
The 256-corner initial-box oracle has maximum support error
2.6645352591003757e-15 over 40 seeded directions. The two NGSIM-derived .6 s
native checks have feasible fraction 1.0 and no reported instance issues;
no arrival or full paper campaign is claimed. Earlier checkpoints below are
historical; the continuous-state viability counterexample is still present.

## Performance/probe follow-up: 30 October 2026

Latest suite: **201 Python tests passed, 18 RDFLib deprecation warnings,
71.58 s; 90 JavaScript tests passed**. Exact comparison at 30/60 steps and
native seeds 1211/2026 passed. All four graph-only mutation probes passed
after repairing phase-linked signal extraction. A generated 12-cell graph
has no graph dead ends but contains the root-reachable continuous state
(5,6,0,0) with no legal terminal continuation; independent LP is infeasible.
This is an exposed limitation, not a repaired global viability guarantee.
See KARS_RESEARCH_FOLLOWUP.md and docs/research_performance/pytest.xml for
current evidence. The earlier measurements below remain historical.

## Earlier verification checkpoint: 30 October 2026

Full current suite: `python -u -m pytest -q --junitxml=docs/research_evidence/pytest.xml`: **190 passed, 18 warnings, 71.81 s**, exit 0. Warnings are RDFLib TriG serializer deprecations. `node --test tests/*.test.mjs`: **90 passed, 0 failed, 6.020 s**, exit 0. An earlier buffered full invocation was interrupted after excessive elapsed time without useful progress output; the unbuffered verbose rerun above completed. No failure was deleted to obtain these counts.

Independent probe (`tools/probes/validate_reproduction.py`): 16 direct control-corner trajectories / 40 seeded support directions, max superposition error 7.105427357601002e-15; missing cache fails; 133 retained graph nodes, zero terminal dead ends; graph-only cap 12 -> 6; physical area score 6 -> 60 m2. KARS_VALIDATION.json records source hashes, actual dependency metadata, thread settings and external SUMO executable version. Graph viability is not a global common-history certificate.

New dataset checks validate feet-to-SI conversion, relative 100 ms timing, source/frame provenance, malformed row quarantine, exact-vs-conflicting duplicates, reused vehicle IDs across collection origins and SUMO initialization. IDM and full MOBIL are checked against independently hand-calculated equations, including both old/new follower incentive terms and the safety threshold. A native test checks actual background command records, beyond equation execution.

Centred-grid schema 2 replaces zero-at-cell-edge partitioning. A 13 m long, 2.13 m wide vehicle now retains its centred safe lane with 1 m cells; a regression checks actual feasible planning. Offline artifacts are invalidated by schema checks, never silently substituted online.

The longitudinal objective leaves lateral controls underdetermined. A separate constrained lateral least-squares tie-break holds longitudinal controls fixed, so the primary objective is unchanged. The known-zero global-optimum test now also asserts zero lateral drift in a symmetric straight corridor. Both primary and tie-break trajectories receive the same analytic segment validation; an invalid tie-break is discarded. This is declared reconstruction behavior, not an author-provided lateral formula.

The RDF ablation test now verifies identical extracted direct constraints yield the same graph and trajectory (1e-7 tolerance), while removing an active graph-derived restriction changes the feasible graph. This distinguishes identical-constraint equivalence from the actual planning effect of semantic facts.

The 1.2 s NGSIM initial-condition rerun measured feasible fraction 1.0, no fallback/collision/supported-rule samples, six background commands and no arrival. Complete paper trials, baseline agreement, arbitrary curved-road dynamics, IoT impairment and global continuous-survivor correctness remain unverified. See KARS_EXPERIMENTAL_RESULTS.md and KARS_REPRODUCTION_LIMITATIONS.md.

## Phase 1: Eq. 11-13

Implementation: kars/research/dynamics.py, PointMassModel, PointState, InputBounds, StateBounds, RoadFrame.

State z=(x,vx,y,vy). Continuous derivative=(vx,ax,vy,ay). Exact discrete zero-order-hold model z_next=A z+B u with the paper matrix; input/state bounds reject violations and never clip. Bounds defaults are declared reconstruction parameters, not reported author values. Fixed straight-road coordinates preserve linearity; curved-road reproduction is not claimed.

Observed: `python -m pytest -q tests/test_research_dynamics.py`: 21 passed in 1.66 s. Independent scipy solve_ivp calculations cover 60 random transitions at three dt values, with absolute tolerance 1e-10. Other checks cover independent lateral motion, every input boundary, invalid state/control/time values, velocity bound rejection, free evolution and SUMO heading/frame round trips.

Not yet verified: full research planner/control integration, offline sub-RS geometry, knowledge-derived constraints and paper experiments. Legacy simulation and browser previews remain separate.

## Phase 2: Eq. 14-19

Implementation: research/reachability.py. InputEffectSet gives c+G[-1,1]^m; input_effect constructs the exact ZOH linear convolution. Two independent axis polygons represent the exact product state set for interval ax/ay. One-metre position strips partition each polygon; SubReachableSet is their four-dimensional Cartesian product. Stored axial adjacency factors the full T as a Boolean Kronecker product. This is a computational factorization, not sampled control rays. Bounds are applied after free-evolution translation.

28 cumulative tests passed in 1.78 s. Independent brute-force control-corner support tests establish small-case superposition; independent LP convex-combination feasibility agrees with every stored transition in the small fixture. Cell unions equal reference control-corner hulls. A missing file or edited transition data raises OfflineDataUnavailable; no silent online graph rebuild.

Limit: pairwise region transition feasibility does not guarantee a common continuous state witness along an arbitrary multi-edge graph path. The later trajectory solve must enforce dynamics jointly. The paper itself does not specify all discretization/abstraction details; this exact axial geometric realization is a declared reconstruction, not claimed author source code.

## Phase 3: semantic extraction

research/knowledge.py implements explicit geometry-aware SPARQL rules on static + current named scene graphs. Six tests verify graph-only speed/shape changes, timed restrictions, phase schedules, protected participants, schema declarations and frame-history isolation. 34 cumulative tests passed in 1.77 s. No general OWL-DL classifier is run. Overlapping speed-zone extraction extends Algorithm 1 containment to partial overlap while preserving the zone shape for downstream intersection; this interpretation is explicit. End-to-end plan mutation acceptance is deferred until the research planner is connected.

## Phase 4: Eq. 20-23

research/restrictions.py checks geometric position intersection, active prohibited half-open time sets and prohibited velocity intervals (open lower endpoint for speed caps). Cells are rejected on any forbidden overlap, a conservative grid abstraction. Four direct category tests pass; combined boolean masks are verified in Phase 5. Endpoint/cap conventions are explicit reconstruction choices.

## Phase 5: Eq. 24-25 and backward viability

research/adjustment.py uses explicit per-layer/per-category boolean masks and sparse Boolean transition multiplication. Backward terminal viability intersects the forward masks; failure retains no false viable prefix. Independent graph reachability, a targeted dead-end graph and static/semi-dynamic/dynamic restriction fixtures pass. This establishes graph path membership, not compatible continuous state witnesses; the trajectory solver must still check dynamics. 45 cumulative tests passed before splitting four direct predicate tests into a standalone Phase 4 module.

## Phase 6: Section IV-A / Eq. 26

research/corridors.py unions spatial sub-RS projections into topological connected components, preserves disjoint regions and builds a temporal area DAG from valid cell transitions. Corridor selection maximizes the actual physical-area sum. Four tests passed: 6 to 60 square metres area scaling, partition-invariance, disconnected/corner-touching components, component membership and exhaustive temporal-area path comparison. The area abstraction still requires the later cell-chain solve and dynamics validation.

## Phase 7: Eq. 27 and merges (declared reconstruction)

research/costs.py implements road-center distance, longitudinal extent ratio and center-velocity difference. Numerical alpha values and merge threshold are mandatory caller inputs because they are absent from the paper. Velocity difference uses an explicitly declared Euclidean norm; extent ratio is the positive ratio described in the prose. Exact author weighting/norm fidelity remains unresolved. Three tests pass: independently hand-calculated cost 10, threshold/adjacency/rectangle-only merging, and rejection of missing/invalid parameters. This is verified implementation of a declared interpretation, not fully verified author equivalence.

## Phase 8: Eq. 28

research/search.py performs exact DAG dynamic programming over geometric sub-RS transitions, using Phase 7 declared cost interpretation. Four tests pass: three distinct weight settings match exhaustive enumeration of every feasible small-graph chain; disconnected terminals and layer-skipping transitions are rejected. Exact author numerical results remain dependent on unavailable cost parameters.

## Phase 9: Eq. 29-31 (explicit typo interpretation)

research/trajectory.py uses geometric corridor x/y bounds, joint four-state A/B equality constraints, speed/acceleration bounds, optional fixed terminal state, and SLSQP. Objective uses position second/third differences and three explicit coefficients; Eq. 31 is interpreted as the conventional third difference and Eq. 29 as independent weights. A feasibility LP rejects abstract graph chains without a common dynamics witness. Polygon/time/speed crossing breakpoints validate each quadratic segment instead of relying on point samples. Obstacles must be provided in ego-reference configuration space by the integration layer.

Six tests pass: analytic cubic-position stencils, known global zero objective, exact joint dynamics, impossible-chain rejection, thin obstacle between time samples, timed red, interior quadratic road-boundary excursion, and fixed terminal conditions. Initial normalization gave a false numerical-convergence result in the known-zero test (objective 0.21009); revised scaling/tolerance repaired it without weakening/removing the test. Solver coefficients are not author-provided values; exact author numerical fidelity remains partial.

## Phase 10: actual SUMO integration

research/planner.py and research/sumo.py connect semantic scene updates, extraction, required offline retrieval/projection, boolean adjustment/backward viability, physical-area corridor selection, geometric DP/merging, joint trajectory solve and continuous sublane/speed requests. The legacy Planner is never called on this path. main.py run --algorithm research dispatches it; setup --algorithm research builds the required cache. Explicit research_config.yaml values are reconstruction choices. Native three-type short runs and cache-dependency/cap-response tests pass. IoT impairment is explicitly rejected rather than silently ignored on this branch.

Observed first default 30x0.1 s native static run (seed 101, duration 2 s): feasible fraction 1.0, zero recorded collisions/rule samples, zero fallback/deviation samples, average speed 8.313709 m/s, acceleration RMS 1.642650, max jerk 35.24114 m/s^3, no arrival (duration cutoff). Initial stage times were slow (adjustment 7.7-8.2 s, SQP 4.4 s per plan); predicate ordering and immutable geometric caching were subsequently optimized without reducing samples. This is not a real-time or comfort superiority claim.

SUMO still enforces independent safeguards. Execution-deviation samples are measured mismatches, not a causal attribution to a particular SUMO safety rule. Crossing advisory remains synthetic; no NGSIM or Frenetix comparison is claimed.

## Continuous-history repair and conditional experiments

research/search.py:witness_dynamic_programming retains exact reachable prefix polygons per axis; only lower-cost covering labels dominate. The first feasible minimum-cost final label is selected using an admissible reverse Bellman bound. Six search tests pass, including exhaustive joint-control LP enumeration and a spurious pairwise-transition counterexample. Search is explicitly budgeted (50,000 labels / 20 s); resource exhaustion is a recorded failure/fallback, not a completeness claim.

The repaired 30-step synthetic 30 km/h condition (2 s duration, seed 1) had feasible fraction 1.0, zero collisions/violation/fallback samples, mean speed 12.928019 m/s and peak measured jerk 59.908862 m/s^3. These results show functionality, not comfort superiority or arrival success. The initial failing campaign and interrupted exhaustive-history attempt remain separate output folders; they are not substituted for successful experiments.

Native signal verification exposed an incorrect hardcoded controlled-link order; the adapter now derives main-road link indices from SUMO. No failing test was removed or weakened. Red-to-green state at the actual switch time is verified from measured traffic-light records. A separate lead-braking fixture keeps the main signal green to avoid confounding the onset event with red-signal braking.


Trajectory performance repair: the larger 60-step experiment exposed excessive dense-SQP time. State equalities are now eliminated algebraically, leaving control variables only; z_k=A^k z0+sum A^(k-1-j)Bu_j is enforced exactly by construction. The same position-difference objective and physical/region bounds remain. All six trajectory tests and four end-to-end planner tests passed after this reformulation. Thread counts affect timing and are recorded separately; no real-time guarantee is claimed.

Priority-policy reconstruction: protected participant restrictions can never be relaxed. An explicitly disabled-by-default situational policy can relax only construction/marking restrictions after strict infeasibility; road boundary, speed and signal constraints remain hard. A test verifies that adding a pedestrian still blocks the relaxed plan. This conditional assessment is a declared interpretation because the paper does not specify an executable ethical decision procedure.

Performance correction after timing review: adjustment now assembles all transition matrices in one edge pass and verifies terminal continuation with one reverse traversal from all terminals. Existing independent mask/matrix/dead-end tests and affected planner tests: 17 passed in 4.12 s. The same 60-step short condition remains feasible with zero fallback/rule/collision samples; current summed recorded stages are about 9.25 s, still far above the 0.1 s planning step. Timings and original source hashes are preserved; no sample or scientific transition was removed to obtain this improvement.
