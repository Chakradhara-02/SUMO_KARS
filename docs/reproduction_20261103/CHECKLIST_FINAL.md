# Final reproduction checklist

Generated at commit 7202b8783da0a6b68d613ba25fdbc539a16944f6. These statuses describe the evidence currently available. The full-route scales remain explicit in the ledger.

| Section | Item | Status | Evidence and scope |
|---|---|---|---|
| Sec. II | IoT sensor network layer | **DONE-AS-RECONSTRUCTION** | [Optional delayed/lossy logical infrastructure channel.](partD/INVESTIGATIONS.md) |
| Sec. II | Knowledge graph layer | **DONE-AS-RECONSTRUCTION** | [Typed RDF and current-frame knowledge view.](../reports/KARS_FORMULA_USAGE.md) |
| Sec. II | Ontology Eq. 1–10 | **DONE-AS-RECONSTRUCTION** | [Implemented supported typed relations and instance validation.](../reports/KARS_FORMULA_USAGE.md) |
| Sec. II | Frame and sequence scenes | **DONE-AS-RECONSTRUCTION** | [Current and historical named graph support.](stage3/PARAMETERS.md) |
| Sec. II | SPARQL retrieval | **DONE-AS-RECONSTRUCTION** | [Operational extraction and changing-graph tests.](stage5/RUNTIME_VALIDATION.md) |
| Sec. III | Dynamics Eq. 11–13 | **DONE** | [Tested independent-axis double integrator.](../reports/KARS_FORMULA_USAGE.md) |
| Sec. III | Offline and online RS Eq. 14–19 | **DONE-AS-RECONSTRUCTION** | [Exact axial linear propagation with a declared grid.](stage5/RUNTIME_VALIDATION.md) |
| Sec. III | Four restriction types Eq. 20–23 | **DONE-AS-RECONSTRUCTION** | [Spatial, speed, time and combined rules.](partD/INVESTIGATIONS.md) |
| Sec. III | Propagation Eq. 24–25 | **DONE** | [Boolean forward/backward viability.](../reports/KARS_FORMULA_USAGE.md) |
| Sec. III | Fault handling | **DONE-AS-RECONSTRUCTION** | [Logged takeover and fallback control.](partD/INVESTIGATIONS.md) |
| Sec. III | Vulnerable road user priority | **DONE-AS-RECONSTRUCTION** | [Native SUMO pedestrian observation and protected restrictions.](partD/INVESTIGATIONS.md) |
| Sec. IV | Corridors Eq. 26 | **DONE-AS-RECONSTRUCTION** | [Connected spatial unions with temporal area chains.](stage5/RUNTIME_VALIDATION.md) |
| Sec. IV | Cost and DP Eq. 27–28 | **DONE-AS-RECONSTRUCTION** | [Declared weights and a measured losing feasible alternative.](partA/DIAGNOSIS.md) |
| Sec. IV | Merge threshold | **DONE-AS-RECONSTRUCTION** | [Algorithm and sensitivity implemented; author value unavailable.](partD/INVESTIGATIONS.md) |
| Sec. IV | Fig. 5b revision | **DONE-AS-RECONSTRUCTION** | [Executable reconstruction, tested tightening.](partD/INVESTIGATIONS.md) |
| Sec. IV | Trajectory Eq. 29–31 | **DONE-AS-RECONSTRUCTION** | [Both printed readings, joint QP and selectable SQP.](stage2c/STAGE2C.md) |
| Sec. V | NGSIM scenes with IDM/MOBIL | **DONE-AS-RECONSTRUCTION** | [Source-derived initial snapshot and reconstructed scene mapping.](stage3/PARAMETERS.md) |
| Sec. V | Static limits, Figs. 6–8 | **NOT-REPRODUCED (measured)** | [80/60 caps do not bind the registered velocity envelope.](partD/static_caps.json) |
| Sec. V | Construction, Figs. 9–11 | **NOT-REPRODUCED (measured)** | [Primary observed collision and standstill; geometry distinctions recorded.](partA/DIAGNOSIS.md) |
| Sec. V | Table I | **PARTIAL** | [Complete five-trial condition table remains pending.](../../results/aggregate/reference5.csv) |
| Sec. V | Frenetix, A*, RS baselines | **PARTIAL** | [Local matched baselines run; public Frenetix integration blocked.](partD/INVESTIGATIONS.md) |
| Sec. V | Red-to-green, Table II/Fig. 13 | **PARTIAL** | [Measured prefixes; full distance and arrival campaigns pending.](stage5/continuous_signal_witness.json) |
| Sec. V | Green-to-red, Table III/Fig. 14 | **PARTIAL** | [Prefix comparisons and nominal channel sensitivity.](stage6/COMPARISON.md) |
| Sec. V | Lead braking, Table IV/Figs. 15–16 | **PARTIAL** | [Four continuous-motion paired windows completed.](partD/lead_binding.json) |
| Sec. V | 15 trials per cell | **PARTIAL** | [Unexecuted; five-trial gate precedes fifteen.](LEDGER.md) |
| Engineering | Tests | **DONE** | [Full suites and city equality evidence.](partD/pytest.txt) |
| Engineering | Harness and ledger | **DONE-AS-RECONSTRUCTION** | [Checkpointed routes and explicit censoring.](LEDGER.md) |
| Engineering | Gallery and ZIP | **PARTIAL** | [Fresh extraction verification is recorded with the archived source hash.](../OUTPUT_GALLERY.html) |
| Engineering | Safety checker guarantee | **DONE-AS-RECONSTRUCTION** | [Old limitation documented and optional conservative checker tested.](partD/INVESTIGATIONS.md) |
| Engineering | Full-route campaigns | **PARTIAL** | [Observed primary route plus separate reconstruction sensitivities.](partA/DIAGNOSIS.md) |
| Author inputs | Unrecoverable experiment settings | **BLOCKED-ON-MISSING-INFORMATION** | [Questions and substitutes recorded for corresponding authors.](MISSING_INFORMATION.md) |

## Section closure counts

A resolved row has status DONE, DONE-AS-RECONSTRUCTION or NOT-REPRODUCED (measured). Counts describe resolved checklist questions.

| Section | Resolved / total | Closure percentage |
|---|---:|---:|
| Sec. II | 5/5 | 100.0% |
| Sec. III | 6/6 | 100.0% |
| Sec. IV | 5/5 | 100.0% |
| Sec. V | 3/9 | 33.3% |
| Engineering | 3/5 | 60.0% |
| Author inputs | 0/1 | 0.0% |

The corresponding author parameters and processed scenes remain unavailable. The result is an auditable research reconstruction with measured negative outcomes.

## Task closure matrix

| Item | Status | Evidence |
|---|---|---|
| A1 | **DONE** | [Saved state replay with masks, terminal counts, restrictions and commands.](partA/stop_forensics.json) |
| A2 | **DONE-AS-RECONSTRUCTION** | [Late infeasibility, higher-cost alternative, execution mismatch and deadlock.](partA/DIAGNOSIS.md) |
| A3 | **DONE-AS-RECONSTRUCTION** | [Conditional settled-lane-center minima and two-area witnesses.](partA/kinematics.json) |
| A4 | **DONE-AS-RECONSTRUCTION** | [Registered calibration and disjoint evaluation; default retained.](partA/DIAGNOSIS.md) |
| B1 | **PARTIAL** | [Measured completed-route throughput subject to RAM cap.](stage5/route_scaling.json) |
| B2 | **PARTIAL** | [Every requested historical slot and its computational/scientific classification.](partB/runtime_triage.csv) |
| B3 | **PARTIAL** | [Slower canonical-equivalent candidate rejected; timing defect corrected before Part B.](partA/sparql_probe.json) |
| C1 | **PARTIAL** | [Five-trial design remains unexecuted at the Part B checkpoint.](../../results/aggregate/primary5.csv) |
| C2 | **PARTIAL** | [Fifteen-trial scale remains gated on completed scale five.](LEDGER.md) |
| C3 | **PARTIAL** | [Separate NGSIM construction table; 80 requested slots.](../../results/aggregate/ngsim5.csv) |
| C4 | **DONE-AS-RECONSTRUCTION** | [Observed and censored counts, route-unit intervals and paired tests.](../../results/aggregate/historical_reruns.json) |
| D1 | **DONE-AS-RECONSTRUCTION** | [Effective sets, velocity range and physical type saturation.](partD/static_caps.json) |
| D2 | **PARTIAL** | [Registered grid and continuous-model mechanism checks.](partD/INVESTIGATIONS.md) |
| D3 | **DONE-AS-RECONSTRUCTION** | [Legacy limitation and optional conservative enclosure checker.](partD/INVESTIGATIONS.md) |
| D4 | **DONE-AS-RECONSTRUCTION** | [Configurable delay/loss/rate with nominal sensitivity.](partD/extensions_summary.json) |
| D5 | **DONE-AS-RECONSTRUCTION** | [Native SUMO pedestrian observations and protected geometry.](partD/extensions_summary.json) |
| D6 | **DONE-AS-RECONSTRUCTION** | [Takeover event and fallback response are logged.](partD/extensions_summary.json) |
| D7 | **PARTIAL** | [Public code installation attempted; dependency/toolchain blockers retained.](partD/frenetix_build_install.txt) |
| D8 | **DONE-AS-RECONSTRUCTION** | [Fig. 5b and merge rule, unknown numerical threshold and sweep spread.](partD/INVESTIGATIONS.md) |
| E1 | **DONE** | [Every missing quantity, substitute and prepared author question.](MISSING_INFORMATION.md) |
| F1 | **DONE-AS-RECONSTRUCTION** | [Published comparisons with scope and uncertainty.](stage6/COMPARISON.md) |
| F2 | **PARTIAL** | [Gallery, index and claim audit updated.](../OUTPUT_GALLERY.html) |
| F3 | **DONE** | [One status and evidence link per checklist item.](CHECKLIST_FINAL.md) |
| F4 | **PARTIAL** | [Final full suites, city equality, smoke and fresh extraction.](stage7/package_verification.json) |
