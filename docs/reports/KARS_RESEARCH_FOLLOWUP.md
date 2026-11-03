> **Historical checkpoint.** Claims and measurements below belong to their recorded source. See the [current ledger](../reproduction_20261103/LEDGER.md) and [Stage 2c closeout](../reproduction_20261103/stage2c/STAGE2C.md) for the current solver and run status. Do not treat earlier coverage scores as reproduction accuracy.

# KARS performance, verification probes and sensitivity follow-up

Current scenario checkpoint: [Stage 2 reconstruction report](../reproduction_20261103/stage2/STAGE2.md),
which retains the failing static/construction behavior. Solver checkpoint:
[Stage 1 reconstruction report](../reproduction_20261102/STAGE1.md).
It records the measured solver fixes, optional viability refinement and
remaining limits. The findings below are the earlier follow-up record, not a
claim that the latest code retains every original defect or reproduces the
paper's full experiment matrix.

Historical measurement snapshot at e1de06f. Subsequent formula and semantic
corrections are described in KARS_FORMULA_USAGE.md; the timings and equivalence
claims below refer to their captured source hashes, not the later code.

Measured on branch research-reproduction, baseline commit 313704b, 30 October 2026.
Reference remains NGSIM-derived initial scenes with IDM/MOBIL background vehicles. No trajectory replay was added. This is not exact paper reproduction.

## Task 1: fixed-scene performance

cProfile measured one 30-step and one 60-step solve before and after. The same source-hashed Peachtree scene (vehicle 21, origin 1163030300, frame 88) was used. The comparison holds bounds, dt=.1, 1 m grid, costs, seed 1211, participants, restrictions and offline schema fixed. Offline cache building/loading and scene assembly are outside the timed solve; online graph projection is included. Tests forbid calling OfflineReachability.build during planning.

Times below are milliseconds, medians of three separate unprofiled solves per condition. They are not cProfile-overhead timings or UI frame rates. Component medians need not sum to the median total. Validation, graph copies and merging also contribute to the total.

| Stage | 30 before | 30 final | 60 before | 60 final |
|---|---:|---:|---:|---:|
| Graph generation/projection | 54.852 | 53.543 | 1271.275 | 1248.421 |
| Adjustment | 199.855 | 95.407 | 4862.229 | 1750.417 |
| Corridor search (areas + temporal search) | 10.398 | 15.895 | 113.918 | 166.030 |
| DP | 15.126 | 15.428 | 174.613 | 174.113 |
| Smoothing/SQP + analytic validation | 231.791 | 167.207 | 1179.064 | 950.310 |
| SPARQL extraction + configuration space | 31.998 | 27.065 | 41.662 | 35.678 |
| Merging | 2.369 | 2.579 | 36.215 | 38.074 |
| Total solve | 590.104 | 432.825 | 7753.401 | 4392.025 |

The complete ResearchKnowledge.query wrapper cumulative times from cProfile are: 30 steps 114.719 -> 151.309 ms; 60 steps 94.811 -> 80.397 ms. These include RDF graph composition and eager evaluation of result rows, plus query compilation where cold. They are not mixed into the unprofiled median table. RDFLib Graph.query itself returns lazy results; its much shorter call time alone is not total SPARQL execution time.

Changes: bounded caches for immutable axial geometry bounds, polygon boundary edges, parsed WKT and prepared query syntax; exact bounding-box disjointness before GEOS predicates; temporal occupancy filtering once per layer; rectangular road coverage by exact bounds. No inputs, set partitions, transitions, costs, solver tolerances or witness budgets changed. Offline data remain mandatory; no online rebuild fallback was introduced.

The 60-step profile reduced forbidden() calls from 4,225,122 to 384,102 by eliminating inactive temporal checks. Graph generation and corridor stages do not all improve: geometry work can move from adjustment to later stages, and allocation/GC variance remains. Bounded cache capacities are recorded in parameter_inventory.json.

Both horizons have exact equality of raw/retained graphs, rejection explanations, constraint sets, corridor geometries, every DP value, selected chains, all state/control floats and the objective. No numeric rounding/tolerance is used for this comparison. SPARQL has no ORDER BY; its constraint rows are compared as an unordered set. An initial strict-order repeat guard failed only on constraint row order; captured graphs, states, controls and objective were identical, with maximum state/control difference zero. The comparator now sorts only constraint rows; a test proves a 1e-14 state change is still detected.

Additional native SUMO runs at seeds 1211 and 2026, duration 1.2 s, six .2 s planning steps, yielded identical saved planned trajectories and metrics against the isolated baseline checkout. These are two short regression episodes, not a complete campaign or evidence for all possible seeds.

Profiles and metadata: docs/research_performance/{before,optimized,final}_*.prof, *_cprofile.txt and before.json/final.json. comparison.json records exact fingerprints. Full canonical graphs are reproducible large working artifacts in outputs/research_performance. The separate optimized cohort isolates performance changes before the signal fix; final includes the signal fix. Eight additional 60-step repeats check output consistency, not timing superiority.

## Task 2: actual verification probes

Superposition: 16 direct control-corner trajectories, 40 seeded support directions; maximum support error 7.105427357601002e-15. Missing offline data fails explicitly. The ordinary graph probe retained 133 nodes with zero terminal dead ends.

| Graph-only mutation | Constraints changed | Plan feasibility before -> after | Retained nodes before -> after |
|---|---|---|---|
| speed_cap | True | True -> False | 440 -> 0 |
| obstacle | True | True -> False | 440 -> 0 |
| geometry | True | True -> False | 440 -> 0 |
| signal_phase | True | True -> False | 440 -> 0 |

The signal probe exposed a real semantic defect: stop areas were materialized only for initially red/yellow phases. Editing the phase triple could leave stale restrictions. Task 2 fixes this separately from performance: all phases carry semantic stop geometry, and SPARQL derives prohibitions from their current graph color and interval. Green -> red, red -> green and interval edits are tested without rebuilding the scene.

**Continuous-continuation counterexamples found.** At dt=.1 s, 1 m grid and 30 steps, the declared research model retains 467 cells with zero graph dead ends in a synthetic road-end fixture. Starting at x=100, vx=7.263384, two legal ax=1.9 inputs reach x=101.4906768, vx=7.643384 inside retained cell (2,0,0). Its continuous maximum-braking stop x is at least 108.793341671 m, beyond the legal x<=108.5 m boundary. An independent 28-step LP enforcing nonnegative vx at every step gives minimum final x=108.795275600 m; adding the legal final bound returns HiGHS status 2 (infeasible). This is a default-resolution counterexample, not a claim about an identified author scene.

A simpler generated two-step, dt=1 s example retains 12 cells with no graph dead ends. From z0=(0,4,0,0), input (2,0) reaches z1=(5,6,0,0), inside cell (1,1,0). Its next x is at least 9 m while the legal bound is 8.9 m; independent one-step LP status is 2. Neither failure is a numerical rounding issue.

This demonstrates the distinction between existential cell-to-cell graph paths and viability of every point inside each cell. The adjustment mathematics was deliberately not changed in this task. Selected trajectories still require a common dynamics witness and analytic collision/boundary validation. The global every-retained-continuous-state guarantee remains false for this fixture; a passing regression records this limitation rather than claiming it is repaired.

## Task 3: parameter inventory and measured sweep

docs/research_sensitivity/parameter_inventory.json lists every research_config.yaml value and distinguishes reported settings from unrecovered author values. It also records objective/norm interpretations, numerical options/tolerances, geometry conventions, prediction assumptions, model/actuator settings, scenario selection, search budgets and performance-only caches.

- Alpha1/2/3: numerical values not recovered; local [1,1,1]. Merge threshold: not recovered; local .25.
- Beta1/2/3: numerical values not recovered; local [.1,.3,1]; Eq. 29 repeats beta2, so the three-coefficient reading is declared.
- Construction: small 6x3 m and medium 8x4.5 m ARE specified. Large is also printed 6x3 m, an unresolved duplication. It is not silently changed. Hypothetical sensitivity dimensions are not author-corrected values.
- Acceleration/velocity bounds, replanning interval, IDM/MOBIL numerical settings, exact source/map selection, full scenario layout, solver implementation/options and normalization are not identified author settings. They are held fixed except where explicitly swept.

Actual design: alpha_i in {.25,1,4}, jointly crossed with merge threshold {0,.25,1}: 81 solves; six one-at-a-time beta perturbations by .25x/4x; nine hypothetical rectangles from lengths {6,8,10} m and widths {3,4.5,6} m, with the near edge fixed at x=116 m. Total: 96 30-step solves on the source-derived initial scene, one seed, no replay.

| Sweep family | Cases | Feasible plans | Distinct feasible chains | Distinct feasible trajectories |
|---|---:|---:|---:|---:|
| alpha_merge | 81 | 81 | 5 | 13 |
| beta | 6 | 6 | 1 | 6 |
| construction_geometry | 9 | 0 | 0 | 0 |

All nine added construction cases retain 192 graph cells but reject the final trajectory with SLSQP "Positive directional derivative for linesearch". These failed solves remain in results.json/CSV; they are not pass rates, arrivals or successful construction reproduction. No solver tolerance/objective was changed to turn them into passes. Alpha/merge choices materially affect the selected plan; this sweep does not identify the authors' weights. Other inventory parameters were not swept/calibrated.

## Tests, reproducibility and limits

Python: 201 passed, zero failures/errors, 71.51 s in JUnit evidence. JavaScript: 90 passed, zero failed. RDFLib TriG serializer emits 18 deprecation warnings in the Python run. Tests add an independent scalar-geometry mask/graph oracle (including holes and disconnected/degenerate road geometry), graph mutations, the continuous counterexample, offline non-rebuild and exact-comparison sensitivity.

Run from this folder in PowerShell:

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:PYTHONHASHSEED='0'
python tools/probes/profile_research.py --label rerun --repeats 3
python tools/probes/research_probes.py
python tools/probes/research_sensitivity.py
python -m pytest -q
node --test tests/*.test.mjs
python tools/reports/report_research_followup.py
```

Before timings came from commit 313704b. For a fresh before measurement, create an isolated checkout with `git worktree add --detach research_cache/baseline_checkout 313704b`, copy tools/probes/profile_research.py into its tools/ directory, then run `python research_cache/baseline_checkout/tools/probes/profile_research.py --label before_recheck --output docs/research_performance_recheck`. Run the current harness with the same output and label final_recheck. Keep matching canonical graphs from each checkout's outputs/research_performance folder for exact comparison. The native comparison helper accepts --project for either checkout. Existing captured native JSONs and .prof files provide compact reviewable evidence without replaying source trajectories.

Remaining limits: both median solves exceed the .1 s planning step; this is not real-time performance. Timings are one machine/scene with three repeats, include GC/allocation variance, exclude scene update/offline load and are not end-to-end simulation FPS. The continuous-state counterexample and nine SQP failures remain unresolved. Original parameter values, authors' processed maps/scenes, full condition campaigns and independent baseline comparisons remain outstanding. No exact reproduction claim.

## Files changed

- Performance: kars/research/{reachability,restrictions,adjustment,trajectory,knowledge}.py.
- Semantic correction: kars/research/knowledge.py (phase-linked stop extraction).
- Reproducible tools: profile_research.py, check_research_native_equivalence.py, research_probes.py, research_sensitivity.py, report_research_followup.py under tools/.
- Tests: tests/test_research_performance.py and tests/test_research_knowledge.py.
- Evidence: docs/research_performance/ and docs/research_sensitivity/. Historical audit/validation documents link to this follow-up.
