> **Historical checkpoint.** Claims and measurements below belong to their recorded source. See the [current ledger](../reproduction_20261103/LEDGER.md) and [Stage 2c closeout](../reproduction_20261103/stage2c/STAGE2C.md) for the current solver and run status. Do not treat earlier coverage scores as reproduction accuracy.

# Fresh evidence-based alignment audit

Snapshot of commit 313704b; its line references and test counts describe that
checkpoint. Subsequent performance work and actual continuous-state and
graph-only mutation probes are recorded in KARS_RESEARCH_FOLLOWUP.md.
The confirmed continuous-state counterexample keeps C3 partially verified.

Audit date: 30 October 2026. Scope: executable `research` branch, not inherited legacy claims. The framework now contains a working mathematical reconstruction, but **complete paper reproduction is not established**. Exact author parameters, author scene selection, independent baselines and full experimental comparisons remain unresolved. A weighted checklist coverage estimate is about **63%**: 10 fully verified items at 1, 20 partial at .5, two external blocks at 0, divided by 32. This is an explicit engineering heuristic, not a scientific fidelity probability; it does not reuse the old audit score.

References below use `file:function:line`, relative to this project directory. Line references identify executable entry points; tests are evidence only for what their assertions actually check. FULLY VERIFIED is scoped to the stated formulation/check, never a claim about original-paper numerical results. Partial rows state the remaining difference.

| ID | Status | Executable evidence | Check / remaining difference |
|---|---|---|---|
| A1 | PARTIALLY VERIFIED | kars/research/knowledge.py:ResearchKnowledge.__init__:42; knowledge_graph/ontology/research.ttl | Declared classes and Eq. 1-10 restrictions checked by test_research_knowledge; not general OWL-DL reasoning or complete instances for every relation |
| A2 | PARTIALLY VERIFIED | kars/research/knowledge.py:begin_frame:52 | Named static/current/history frames and previousFrame links tested; full scene taxonomy not independently proven |
| A3 | FULLY VERIFIED | kars/research/sumo.py:observe_knowledge:106 | Measured TraCI states update each frame; native tests persist actual RDF; simulated sensing, not physical sensor detection |
| A4 | PARTIALLY VERIFIED | kars/research/knowledge.py:restrictions:132 | SPARQL derives restrictions from semantic geometry/caps/time, not serialized Constraint rows; geometry functions implemented, broader reasoning partial |
| A5 | FULLY VERIFIED | kars/research/planner.py:ResearchPlanner.plan:46 | Graph-only cap mutation changes feasible graph/plan in test_research_planner; identical extracted direct restrictions retain the same plan (see numerical checks) |
| B1 | FULLY VERIFIED | kars/research/dynamics.py:PointMassModel:73 | Independent solve_ivp and closed-form A/B tests, ax/ay bounds, lateral velocity, frame round trips; test_research_dynamics |
| B2 | PARTIALLY VERIFIED | kars/research/reachability.py:OfflineReachability.project:192 | Point initial state and bounded input sets supported; general uncertain initial set P not implemented |
| B3 | FULLY VERIFIED | kars/research/reachability.py:input_effect:61; InputEffectSet.project:57 | Linear control-effect superposition, cached projection; independent corner/support probe; missing cache fails |
| B4 | PARTIALLY VERIFIED | kars/research/reachability.py:_axis_offline:88; OfflineReachability.load:162 | Cached exact axial polygon propagation and factored cell-intersection T tested against LP; cell abstraction can retain incompatible continuous histories |
| B5 | PARTIALLY VERIFIED | kars/research/reachability.py:_partition:74; kars/research/experiments.py:condition_manifest:9 | Centred 1 m position cells, 30 x .1 and 60 x .1 manifests; full campaigns incomplete; short integration fixtures deliberately use smaller horizons |
| C1 | FULLY VERIFIED | kars/research/restrictions.py:forbidden:5 | Four prohibited-set forms, time/speed boundaries, geometry intersection; test_research_restrictions and adjustment |
| C2 | FULLY VERIFIED | kars/research/adjustment.py:adjust_reachable_set:22 | Explicit existence masks and sparse Boolean propagation; independent matrix/graph assertions |
| C3 | PARTIALLY VERIFIED | kars/research/adjustment.py:assert_terminal_viability:64 | Every retained graph node has root/terminal path; does not prove common continuous history for every survivor |
| C4 | PARTIALLY VERIFIED | kars/research/sumo.py:run_research:179 | Empty graph / failed solver trigger bounded braking and recorded fallback; human handover absent |
| C5 | PARTIALLY VERIFIED | kars/research/planner.py:ResearchPlanner.plan:46 | Protected participant restrictions never relaxed in tested conflict; optional infrastructure policy is declared engineering interpretation |
| D1 | FULLY VERIFIED | kars/research/corridors.py:drivable_areas:42 | Physical unions and disjoint connected components; partition/corner/disconnection tests |
| D2 | FULLY VERIFIED | kars/research/corridors.py:select_corridor:60 | Temporal area DAG built from cell transitions; exhaustive small temporal-area path oracle |
| D3 | FULLY VERIFIED | kars/research/corridors.py:DrivingCorridor:19 | Sum of actual 2D area; width change gives score 6 to 60 m2, not node count |
| D4 | PARTIALLY VERIFIED | kars/research/costs.py:cost_terms:29 | Three specified terms and hand-calculated cost 10; alpha values, f3 norm and threshold not recovered from authors |
| D5 | PARTIALLY VERIFIED | kars/research/search.py:dynamic_programming:87; witness_dynamic_programming:23 | Exact DAG DP verified exhaustively; compatible-prefix refinement checks common histories but has explicit resource budget; largest area corridor selected before witness search |
| D6 | FULLY VERIFIED | kars/research/costs.py:merge_subcorridor:44 | Adjacent low-cost cells merge only to rectangles; disconnected/L-shaped unions rejected; threshold supplied explicitly |
| D7 | PARTIALLY VERIFIED | kars/research/trajectory.py:optimize_trajectory:93; segment_valid:61 | Real SLSQP, position differences, geometric/state/input bounds and joint dynamics; independent known-optimum/stencil checks; paper typo interpretation, extra lateral tie-break and non-author weights |
| E1 | PARTIALLY VERIFIED | kars/research/sumo.py:run_research:179 | Three native scenario categories exercised; synthetic reconstructed road, not identified paper episodes |
| E2 | BLOCKED BY EXTERNAL DEPENDENCY | kars/research/experiments.py:condition_manifest:9 | 15 seeds/size enumerated; small/medium executable, repeated large dimensions unresolved; matched trial results absent |
| E3 | PARTIALLY VERIFIED | kars/research/sumo.py:experiment_signal_state:140 | All timing ranges enumerated; actual SUMO signal/brake onset tests pass; full 60-step condition results/figures not reproduced |
| E4 | BLOCKED BY EXTERNAL DEPENDENCY | kars/research/experiments.py:condition_manifest:9 | Baseline rows emit BLOCKED and no metrics; public Frenetix source found but version/runtime/adapter unvalidated; legacy methods are not independent references |
| E5 | PARTIALLY VERIFIED | kars/research/sumo.py:outcome_flags:63; run_research:179 | Arrival, collision-free arrival and compliant_success separate; measured mean speed/RMS/jerk; supported-rule scope limited and full pass-rate trials incomplete |
| E6 | PARTIALLY VERIFIED | kars/research/ngsim.py:load_ngsim:57; initialize_sumo_routes:138; kars/research/traffic_models.py:IDMMOBILController:54 | Real source-hashed NGSIM initialization and separately tested IDM/full MOBIL commands; reconstructed map, exclusions, no replay or author scene equivalence |
| F1 | PARTIALLY VERIFIED | tests/test_research_*.py; tools/probes/validate_reproduction.py:validate:16 | Unit, numerical and native checks; full paper trials/baseline agreement, arbitrary curved roads, impairment and global continuous-survivor correctness have no passing validation |
| F2 | PARTIALLY VERIFIED | kars/research/experiments.py:run_manifest:32; kars/research/sumo.py:run_research:179 | Source/input hashes, seeds, configs, data selection and commands recorded; original tables cannot yet be recreated |
| F3 | PARTIALLY VERIFIED | main.py:main; kars/simulation.py:run_simulation | Research CLI/native/UI dispatch wired and cache dependency tested; inherited legacy methods and historical reports remain separate; exhaustive dead-code elimination not performed |
| F4 | PARTIALLY VERIFIED | kars/research/sumo.py:run_research:179 | Metrics explicitly say exact_paper_reproduction=false; README now distinguishes branches; historical release documents are not current scientific evidence |

## Verification probes

P1: tools/probes/validate_reproduction.py independently enumerates 16 two-step control-corner trajectories and 40 seeded support directions. Maximum direct-versus-projected support error: 7.105427357601002e-15. Cached-input deletion fails explicitly. Test_research_reachability also checks small transition feasibility against independent LPs.

P2: test_research_planner mutates an RDF-only speed cap and checks both the extracted cap and the actual feasible graph/plan change. An identical direct-constraint bypass must produce the same graph and longitudinal/lateral states: equivalent constraints are expected to yield equivalent planning. Removing the graph's operational constraints changes feasibility. Legacy KARS/RS/RS_NO_TRAFFIC/A* ablation from the original audit remains a historical negative result; this branch does not repair their formulations or relabel them as references.

P3: fresh probe retained 133 graph nodes, zero nodes without terminal continuation. This is deliberately a graph statement. The spurious pairwise-transition regression demonstrates why selected-path LP/SQP and compatible-prefix refinement are still needed.

P4: actual geometry score changes from 6 to 60 m2. Independent partition-invariance and exhaustive temporal-corridor tests pass.

P5: native tests run static, semi-dynamic and dynamic SUMO with required cache and assert recorded knowledge/projection/adjustment/area/corridor/DP/merge/SQP stages. Actual stage timings reside in each plans.json; local timings are seconds, so real-time performance is unverified. Full test counts and measured runs are recorded in KARS_MATHEMATICAL_VALIDATION.md and KARS_EXPERIMENTAL_RESULTS.md.

## Highest-impact remaining gaps and acceptance tests

1. Author data/road equivalence (ngsim.py): author scene identifiers and map transform must reproduce the same participants/initial states without undocumented exclusions.
2. Independent baselines (experiments.py): version-pinned adapters must run identical episodes without calling KARS graphs/costs and record measured metrics.
3. Complete evaluation (run_manifest): run every unblocked condition, all 15 construction seeds, full episode duration, retain failures and compare statistics with Tables I-IV.
4. Unpublished objective choices (costs.py, trajectory.py): obtain author values/norm/typo clarification; test hand cases and rerun all metrics.
5. Continuous-history viability (adjustment.py, search.py): independently establish common-history witnesses for all survivors or label the graph abstraction; never equate pairwise reachability with global dynamics feasibility.
6. Runtime and completeness (search.py, trajectory.py): measure p50/p95/max stage latency and exhaustion across complete campaigns; no real-time claim until deadlines are met.
7. SUMO execution fidelity (sumo.py): verify closed-loop tracking over completed journeys and distinguish SUMO safeguard intervention causally from ordinary tracking error.
8. Construction ambiguity (condition_manifest): author-corrected large dimensions and layout, then 15 measured trials per size.
9. Ontology/reasoning scope (knowledge.py): validate all requested scene relations and independent semantic fixtures, beyond class presence and current custom spatial predicates.
10. IoT/general roads (sumo.py, dynamics.py): implement or retain explicit rejection; add delayed/lost observations and curved-road numerical/geometry oracles before fidelity claims.

Continue in that dependency order: lock data/parameters, validate adapters, run matched complete campaigns, investigate failures, then revise this audit. Passing local tests alone cannot make partial experimental rows fully verified.
