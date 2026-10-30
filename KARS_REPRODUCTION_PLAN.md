# KARS reproduction plan

Reference: Chen et al., IEEE IoT Journal 12(23), DOI 10.1109/JIOT.2025.3613790. Supplied 15-page PDF read, including equations 1-31, Algorithm 1, Figures 1-16, Tables I-IV. Audit and both probe scripts read. Existing Python, RDF/SPARQL, SUMO, frontend and test paths inspected. Preserve legacy and city behavior; implement research modules with independent numerical tests. Never conflate browser bicycle previews with research control.

## External/underspecified inputs

- Original processed NGSIM subset and coordinate transforms are not supplied.
- Frenetix and the cited reference RS implementation are not included.
- Eq. 27 describes terms in prose, but does not provide numerical alpha weights, normalization conventions or merge threshold. Expose declared reconstruction parameters; do not label them author values.
- Eq. 29 repeats beta2, while prose names three coefficients; Eq. 31 prints x_(p-3). Use three independent declared coefficients and the conventional third position difference if implementing the justified reconstruction; report this interpretation.
- Table I prints small and large as 6x3 m; medium is 8x4.5 m. Exact size reproduction blocked pending clarification.
- Eq. 15 applies to the linear unconstrained dynamics. Input effects must not be speed-clipped in the zero-state offline set; apply physical state bounds after projection.

## Requirement traceability

| Requirement | Expected behavior | Existing code / discrepancy | Required change | Verification | Dependencies | Status |
|---|---|---|---|---|---|---|
| II, Eq. 1-10 | Ontology, geometry, static/dynamic and frame/sequence scenes | knowledge.py serializes precomputed constraints; missing classes | Semantic entities, typed geometry, scene identities and graph-derived restrictions | Mutating graph-only facts changes constraints and plans | Geometry/time schema | NOT STARTED |
| II, Algorithm 1 | Query lane slices within speed zones | constraints.rq reads literal Constraint rows | Geometry-aware SPARQL containment/overlap and semantic entity queries | Graph cap/shape mutations; no prebuilt Constraint required | Ontology, spatial functions | NOT STARTED |
| III-A, Eq. 11-13 | z=(x,vx,y,vy), independent bounded ax,ay; exact A/B dynamics | models.State has scalar x/v and lane | Separate immutable four-state research model with continuous/discrete equations and SUMO coordinate adapter | Independent ODE/closed-form oracle; bounds and lateral motion | None | VERIFIED kernel/coordinate adapter; control integration pending Phase 10 |
| III-A, Eq. 14 | Reachable states for initial/input sets | Four-action capped sample graph | Finite geometric state sets with declared discretization error | Exhaustive small reference and containment | Four-state model | VERIFIED kernel, cached geometry/transition integration pending online planner |
| III-A, Eq. 15 | A^k z0 + sum A^j B U | Python transition records unused; browser nonlinear library separate | Exact linear input-effect zonotope; online projection | Independent control-corner enumeration; no preprojection speed clipping | Four-state model | VERIFIED kernel, cached geometry/transition integration pending online planner |
| III-A, Eq. 16-19 | Offline sub-RS forward propagation and reusable T(j,i) | Rebuilds every online graph | Persist geometric partitions and transition relations; require cache online | Missing/corrupt cache fails explicitly; projection/transition oracle | Geometric reachable sets | VERIFIED cache and factored T; final planner integration pending |
| III-B, Eq. 20-23 | Spatial, spatial+speed, spatial+time, spatial+time+speed prohibited sets | Scalar interval predicates | Sub-RS geometric intersection and explicit boolean vectors | Each forbidden set independently and combined | Graph constraints + sub-RS geometry | NOT STARTED |
| III-B, Eq. 24-25 | Boolean filtering and T propagation | Removes edges and forward-unreachable nodes | Explicit existence masks and Boolean-semiring transition propagation | Matrix oracle and graph enumeration | Offline T | NOT STARTED |
| III-B and V-A | Every retained node connects root to terminal | 112/487 audited dead ends | Forward/backward viability; explicit fallback outcome | Every survivor has both root and terminal path | Transition graph | NOT STARTED |
| III-B failure/priority | Empty sets -> controlled braking/fallback; VRU protection | Bounded legacy braking; no VRU rule | Research failure semantics and explicit semantic priorities | Empty-layer/VRU conflict fixtures | Restrictions | NOT STARTED |
| IV-A, Eq. 26 | Connected disjoint areas, temporal corridors, sum of physical 2D areas | Terminal-lane groups and sample-count proxy | Geometric union/components and area ranking | Area scaling, partition invariance, adjacency checks | Viable geometric sub-RSs | NOT STARTED |
| IV-B, Eq. 27 | Road-center distance, extent ratio, center-velocity difference | Different custom cost | Explicit mathematical interpretation with configurable non-author weights | Hand-calculated objective terms | Geometric areas; ambiguity documented | NOT STARTED |
| IV-B, Eq. 28 | Optimal feasible temporal sub-RS chain | DP recurrence exists on wrong states | Research DP on reusable feasible transition graph | Exhaustive small multitree oracle | Paper costs + viable graph | NOT STARTED |
| IV-B rectangle merging | Adjacent low-cost-difference cells form rectangles | Missing | Threshold-based geometry-checked merge | Reject disconnected/nonrectangular unions | Costs/DP; threshold unspecified | NOT STARTED |
| IV-C, Eq. 29-31 | SQP inside geometric longitudinal corridor bounds | Scalar acceleration smoothing around samples | Position-based independent coefficients/stencils and genuine region bounds | Polynomial derivative/independent optimization oracle | Merged corridor | NOT STARTED |
| V-A / Figs. 6-8 | Static markings and speed 80/60/30 km/h; 30x0.1 s, 1 m grid | Synthetic different defaults | Labeled condition manifests and reproducible runs | Units/condition coverage and measured outputs | Research pipeline + dataset | NOT STARTED |
| V-B / Figs. 9-11 / Table I | Construction sizes, 15 trials, Frenetix/A* | Generic synthetic trials | Dataset/baseline adapters; never fabricate missing data | Complete condition matrix and independent metrics | External size clarification/data/baselines | BLOCKED exact reproduction |
| V-C / Figs. 12-14 / Tables II-III | 60-step signal experiments, red->green 1-6 s, green->red 1-4 s | Fixed 42/3 s schedule | Explicit timing-conditioned scenarios | Exact scheduled switch times | Research pipeline | NOT STARTED |
| V-C / Figs. 15-16 / Table IV | Lead brake onset 1-4 s, compare cited RS | Fixed 12 s lead event | Conditioned braking scenarios and independent reference | Onset assertions and measured comfort | Research pipeline/reference RS | NOT STARTED |
| V / datasets | NGSIM-derived scenes, IDM/MOBIL background traffic | Synthetic SUMO routes | Pinned data provenance and explicit model validation | Dataset hash/frame mapping/model checks | External data | BLOCKED exact reproduction |
| Engineering/testing | Independent math, unit/integration/regression, timings | 96 Python/90 JS audit pass; no exact math tests | Phase-specific scientific tests, source provenance, commands | Run each phase checks then full regression | Each phase | IN PROGRESS |
| Evaluation | Separate arrival, collisions, compliance, feasibility and intervention | success ignores rule violations | Distinct recorded outcomes | Arrival+violation cannot count compliant success | Integration | NOT STARTED |
| Final independent audit | Fresh classifications with evidence, no inherited score | Original audit external | Reaudit each original A1-F4 with tests/lines | No completion claim without evidence | All implemented phases | NOT STARTED |

## Phase checkpoint and commits

Phase 0: paper and source mapping complete; external limitations declared. Baseline existing code and this plan in Git before implementation. Subsequent commits contain verified phase changes and test evidence. A failed verification blocks dependent phases. Missing external data blocks exact experimental claims, not implementation of unambiguous mathematics. Continuation checkpoints identify the exact next requirement; no placeholders count as implemented algorithms.

Phase 1 checkpoint: research/dynamics.py implements Eq. 11-13 with continuous derivative and exact zero-order-hold A/B matrices, independent ax/ay, explicit input/velocity checks without clipping, and SUMO heading/road-coordinate conversion. 21 tests passed (independent solve_ivp oracle over 60 random transitions, boundary rejection, lateral motion and coordinate round trips). Legacy state/control remains isolated.

Phase 2 checkpoint: exact control-effect zonotopes and independent axial polygon factorization implemented, with position-strip sub-RSs and factored reusable transitions. Cache checksums/model parameters are validated; missing/corrupt relations fail explicitly. 28 cumulative dynamics/reachability tests pass, including independent control-corner support and transition LP oracles. At 30x0.1 s, 1 m grid: cache build 0.091 s, load 0.061 s, project 0.057 s, 3,243 online cells and 17,606 edges in the measured local fixture. These are local timings, not paper results.

Phase 3 checkpoint: separate research ontology contains all ten requested classes and formal Eq. 1-10 declarations. Named frame graphs retain sequence links. Operational restrictions are derived from semantic speed zones, geometries, participants and signal phase entities with geometry-aware SPARQL, never Constraint row round trips. Six extraction/schema tests pass (34 cumulative); graph-only cap and geometry mutations alter retrieved restrictions. Full plan-response acceptance remains pending the research planner integration. General OWL-DL inference is not claimed.

Phases 4-5 checkpoint: four geometric prohibited-set predicates, explicit boolean masks and sparse T propagation implemented. Every retained node is forward-reachable and has terminal continuation in tested fixtures; no horizon path yields an explicit failure and empty viable graph. This corrects the research branch rather than changing legacy historical results.

Phase 6 checkpoint: physical geometry unions/components, temporal area graph and Eq. 26 maximum-area corridor implemented; four targeted tests pass.

Phase 7 checkpoint: three numerical/geometry tests pass. Exact author weights, threshold and velocity-norm convention remain unspecified; the implementation requires explicit values and labels its interpretation. Downstream reconstruction uses these declared inputs and cannot claim exact numerical paper reproduction.

Phase 8 checkpoint: geometric-chain DP optimum and path reconstruction verified against exhaustive enumeration; four targeted tests pass.

Phase 9 checkpoint: constrained research trajectory solve and analytic segment validation implemented; six targeted tests pass after repairing an objective-scaling convergence failure. Full SUMO integration and experiment matrices remain next.

Phase 10 checkpoint: actual research CLI dispatch and native speed/sublane execution verified for three synthetic scenario types in short integration fixtures. All phases remain reconstruction-level where author choices/data are missing. UI/city and legacy algorithms preserved; research frontend exposure is intentionally not switched on by default.


Phase 11 checkpoint: condition manifests now enumerate static 80/60/30 km/h, small/medium construction alternatives (15 seeds each), red-to-green 1-6 s, green-to-red 1-4 s, and lead-braking onset 1-4 s. Large construction and independent baseline conditions are explicitly BLOCKED. Missing NGSIM is declared; no synthetic results are labeled exact reproduction. Native red-to-green and lead-event timing tests exercise actual SUMO, not only schedule helpers. Complete condition campaigns and author comparisons remain incomplete.

Integration repair: the first 30 km/h native condition exposed a spurious pairwise-connected cell chain. Joint LP correctly rejected it. A compatible-prefix multitree refinement with exact axial prefix sets, safe dominance and an admissible reverse-Bellman lower bound now finds a continuous witness; independent exhaustive control-LP comparison passes. The same 30-step condition then measured feasible fraction 1.0 instead of 0.0. Explicit 50,000-label / 20-second exhaustion produces fallback, never false feasibility. This additional refinement is declared, not attributed to unpublished author code.
