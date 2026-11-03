> **Historical checkpoint.** Claims and measurements below belong to their recorded source. See the [current ledger](../reproduction_20261103/LEDGER.md) and [Stage 2c closeout](../reproduction_20261103/stage2c/STAGE2C.md) for the current solver and run status. Do not treat earlier coverage scores as reproduction accuracy.

# Reproduction limits and continuation checkpoint

Latest formula correction: KARS_FORMULA_USAGE.md documents all 31 equations
and fixes to ontology instances, exact source speed-limit units, bounded-box
initial sets, explicit Eq. 29 readings and aggregate metrics. Current testing:
217 Python / 90 JavaScript passes. General OWL-DL inference, arbitrary
nonconvex initial sets and uncertain-root native control remain unsupported.
The current map has no known walkways or stop/yield signs; APIs are tested
without fabricating those observations. Earlier timing and audit tables are
snapshots, not new measurements of this subsequent semantic correction.

Latest follow-up: KARS_RESEARCH_FOLLOWUP.md records fixed-scene median solves
of .433 s (30 steps) and 4.392 s (60 steps), exact plan comparisons, all four
graph mutation probes, 201 passing Python tests and the 96-case sensitivity
sweep. It confirms a root-reachable continuous state inside a retained cell
with no legal terminal continuation, and nine construction SQP failures.
These limits remain unresolved; neither real-time nor global continuous
viability nor exact reproduction is established.

Status on 30 October 2026: functional, numerically tested research reconstruction; **not a complete reproduction of the paper's experiments**. The city/legacy planners and browser bicycle previews are separate implementations. Selecting `research` runs the new native geometric pipeline.

1. The paper does not supply numerical alpha/beta values, merge threshold, or an unambiguous velocity-difference norm. `research_config.yaml` contains declared reconstruction values. Eq. 29's repeated beta2 is interpreted as three independent weights; Eq. 31 uses the conventional third difference. Independent lateral centre tracking breaks longitudinal-objective ties without changing longitudinal controls. These are explicit choices, not recovered author settings.
2. Geometric position/velocity sets are exact for the separable linear point-mass input model before discretization, but cell intersection pruning is conservative. Pairwise cell transitions can admit incompatible histories. Backward viability certifies graph paths; only the selected trajectory receives a joint dynamics and analytic segment check. Compatible-prefix refinement is budgeted at 50,000 labels / 20 seconds and can fail safely. No global continuous-history certificate or real-time guarantee is claimed.
3. Road coordinates are fixed to a straight road; general curved-road equivalence is unverified. Axis-aligned bounding-box configuration-space inflation is conservative for arbitrary polygon shapes. Perfect TraCI observations and constant-velocity participant predictions are explicit assumptions. IoT impairment parameters are rejected on the research branch, not simulated.
4. RDF supplies actual semantic inputs to planning, with geometry-aware SPARQL and frame history. The ontology declares the requested classes/restrictions, but this is not a general OWL-DL reasoner. Instance completeness for every paper relation is unverified. Infrastructure relaxation is an optional, disabled-by-default engineering policy; vulnerable participants, speed, signals and road bounds remain protected. Human handover is not implemented.
5. The supplied `export.csv` is now validated and connected. It is a mixed Peachtree/US-101 subset, not the identified author subset. Relative times are checked; ambiguous Peachtree epoch metadata are not silently repaired. Source-hashed frame selections and SI transformations are recorded. The SUMO adapter uses measured initial conditions on a reconstructed three-lane straight road, excludes incompatible participants with reasons, initializes SUMO lateral velocity to zero, then evolves traffic with IDM/MOBIL. It is **not trajectory replay or recovery of the authors' map**.
6. Table I repeats 6 x 3 m for small and large construction areas. Large-area exact conditions remain blocked; no invented replacement dimension is used. Small/medium synthetic alternatives are executable. Complete 15-trial condition campaigns, original-data figures and statistical comparisons remain outstanding.
7. Independent paper baselines are not integrated. Public Frenetix source exists at https://github.com/TUM-AVS/Frenetix-Motion-Planner (observed HEAD fc6e7708ba384f991c2a0a07b7300ab52276c70f). Its documented Linux/CommonRoad environment, paper-specific version and scenario conversion are not validated here. A Windows binary download attempt for frenetix 2024.1.1 found no compatible distribution. This does not establish that a source build is impossible. Existing legacy A*/RS methods share project abstractions and cannot serve as independent paper references.
8. SUMO safeguards remain enabled. Deviation samples measure tracking mismatch, not causal safety intervention. Compliance metrics cover supported speed/stop/boundary/marking/construction rules, not every traffic law. Short runs ending at a duration limit are not successful arrivals. Some early smoke runs exhibit high jerk and cannot support a comfort superiority claim.
9. The tested environment differs from the inherited lock file: Python 3.10.11, NumPy 2.2.6, SciPy 1.15.3, Shapely 2.1.2, pandas 2.3.3, RDFLib 7.6.0, TraCI/sumolib 1.28.0. `sumo --version` reports **1.28.0**, while installed eclipse-sumo package metadata says 1.27.1. `KARS_VALIDATION.json` records both. The legacy lock is not evidence that its environment was tested for research.

## Next reproducible work

After the recorded regression checks, run the complete synthetic condition matrix using `tools/campaigns/research_experiments.py`; retain per-run source/input hashes and failures. Start with `static_80kmh static_60kmh static_30kmh construction_small_1 construction_medium_1`, duration 8 seconds. Inspect feasibility and timing before expanding to 15 seeds. This is an outstanding campaign, not completed evidence.

For exact reproduction, obtain author scenario IDs/coordinate maps, numerical cost parameters, corrected large construction geometry, and the independent baseline versions. Integrate each baseline in a compatible environment, verify identical initial conditions and metrics, run the full experiment matrix, then reclassify E1-E6. Do not relabel synthetic measurements as paper results.

Rebuilding an offline cache is explicit (`main.py setup --algorithm research`); schema-1 artifacts are invalid after centred-grid schema 2. Online planning never silently rebuilds a missing/corrupt cache. Restart an already-running dashboard process to load new Python modules before selecting the experimental research planner.
