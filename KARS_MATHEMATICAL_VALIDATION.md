# Mathematical validation ledger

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
