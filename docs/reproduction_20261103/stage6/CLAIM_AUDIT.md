# Adversarial documentation audit

Scope: current research entry points, research reports and the distinction between the city demo, matched local baselines and published evidence. Historical artifacts retain their original source and measurements. They are marked historical rather than silently updated with new values.

| Claim or possible misreading | Evidence and correction |
|---|---|
| Native default smoothing is SQP | The paper names SQP. The registered current fixture replay selected direct convex QP; README and the native diagnostic label now say which solver is actually selected. SLSQP and hybrid remain available. |
| The old follow-up is the latest sweep or its solver failures are still the current result | The dated follow-up is archived. The current ledger, Stage 2c solver replay and Stage 3 disjoint calibration/evaluation replace that claim. Its historical outcomes are not combined with current counts. |
| An old checklist percentage is exact reproduction accuracy | A checklist score measures its own historical rubric only. It cannot establish equality of equations, trajectories or published trials. The index reports evidence and missing scope instead of a fidelity percentage. |
| Local RS/A*/Frenet results are author-version independent baselines | The Stage 4 report names the local restrictions and actuators. RS is a current-frame ablation, A* shares the lattice, and the sampler is not Frenetix. Table rows explicitly identify those mismatches. |
| Finite-horizon feasibility, stopping safely, or a zero-collision prefix is arrival success | Strict success requires a verified arrival plus zero collisions and supported-rule samples. Interrupted and absent runs are not silently turned into successes or zeros for unavailable means. Diagnostic windows are reported separately. |
| A completed five- or fifteen-trial campaign supports broad performance claims | The full-route campaign has a measured runtime blocker. Its recorded attempts and pending slots are distinct; unsupported full-route means remain unavailable. |
| Every retained reachable state has continuous continuation | Default backward viability is on graph cells. Continuous validation is for the selected trajectory and its modeled constraints. Optional refinements and known counterexamples do not justify a global proof. |
| The fitted weights, braking protocol, scene or large construction dimensions are recovered author settings | The inventory distinguishes values stated in the paper from defaults and reconstruction choices. The calibration split, both Equation 29 readings and alternative geometry hypotheses are explicit. The reference uses source-derived initial conditions with IDM/MOBIL, not trajectory replay. |
| Semantic forecasts enforce all traffic laws and guarantee physical safety | The supported rule set, conservative footprint approximation and known actuator discrepancy are documented. A tested modeled constraint check is not arbitrary future-traffic safety. |
| Full RDF history or full raw cell graphs are always exported | Compact campaign storage intentionally keeps current RDF and selected-chain data; it does not change the operational query view. The native equivalence regression checks controls and executed profiles. |
| Tracking-deviation samples are authoritative SUMO override counts | The true counter is unavailable. It is null; the separate measured proxy is labeled and never substituted into the exact field. |
| Faster geometry makes the system real time | Profiled stages and deadline failures are reported separately. No real-time guarantee or city-display FPS inference is supported by these measurements. |
| The runtime change removes the full-route blocker | The [runtime gate](../stage5/RUNTIME_VALIDATION.md) checks canonical rules, selected chains, motion, corridor, objective and residuals. Runtime changes differ by fixture, and one short-window speedup does not establish throughput. |
| A wall kill counts as a scientific route failure | Current aggregates exclude computational censoring and controller/simulator errors from the scientific denominator. Historical checkpoint classifications are preserved in the triage records. |
| The segment checker proves arbitrary continuous physical safety | The default legacy event checker misses a tested narrow speed/time boundary. An optional conservative interval checker uses outward enclosures and fails closed on unresolved segments. Its bounded modeled guarantee does not imply arbitrary physical safety; the default is unchanged. |
| The inherited lock and historical test counts describe the fresh environment | The pinned dependency closure and clean environment logs are current. Older evidence retains its original environment and source hash. External SUMO remains an explicit dependency. |

No paper number is treated as a local measurement. No initial-state, objective, safety or result-selection setting was changed to improve agreement after comparison. The evidence supports a documented reconstruction with behavioral and runtime failures, not exact reproduction.

Current checklist follow-up corrections:

| Claim or possible misreading | Evidence and correction |
|---|---|
| Stage timing sums always include failed planner work | Before source 7202b87, a stage raising an exception omitted its elapsed time. Historical route/cycle wall times remain valid, but successful-stage sums undercount failed work. The regression and corrected try/finally clock are in Part A. |
| Three raw lane-boundary crossings reproduce two construction avoidance maneuvers | The selected horizon variant crossed boundaries before the first work area and did not clear it. Area-clearance audits are separate from the preregistered selection score. Neither primary nor held-out selected variant reproduces the two-area route behavior. |
| The planner and SUMO have identical longitudinal actuation limits | The archived ego type uses accel 1.5, decel 2, maxSpeed 16; the planner uses ax [-4,2] and a 22.222 m/s cap in the 80 km/h case. This measured mismatch was not silently retuned. |
| Native pedestrians and delayed infrastructure establish broad safety or communications fidelity | Native protected observations and one-seed delay/loss/rate diagnostics exercise the optional reconstruction. These short windows do not establish full-route yielding performance, population benefits or the authors' unspecified network model. |
| A censored attempt or initialization error is an observed scientific failure | Wall/RAM censoring, simulator/worker errors and observed non-arrivals have separate classifications. In particular the 20 m red-start insertion error cannot be interpreted as a planning outcome. |
| A one-route confidence interval estimates mean uncertainty | A single-route mean confidence interval is unavailable. Wilson success intervals remain labeled with their raw denominator; paired bootstrap units are matched routes, never replans. |
| Completing checklist questions means exact numerical reproduction | Closure counts include documented negative outcomes and reconstructed algorithms. Missing author settings and unexecuted campaign scales remain explicit, and no fidelity percentage is inferred. |

Collision-event totals use the recorded SUMO collision notifications and may include repeated contact notifications across simulation ticks. They are not counts of distinct physical crashes.
