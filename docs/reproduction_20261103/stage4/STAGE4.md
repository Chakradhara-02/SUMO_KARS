# Stage 4: matched experiment harness

The native adapters share initialization, ego dimensions and four-state model bounds, TraCI actuator, supported-rule evaluation and measured outcome definitions. The original city and legacy planners remain available and separate. No recorded trajectory is replayed.

| Method | Operational difference |
|---|---|
| KARS | Full queried spatial, velocity and timed restrictions. Scheduled signals and reconstructed braking intent where applicable. Geometric DP/corridor selection and certified QP. |
| RS | Same planner and smoothing. Only rules active now are held over the horizon; current signal is held, actors extrapolate current velocity, and no future schedule or braking message is supplied. This is a matched ablation, not the authors' independent RS implementation. |
| A* | Same spatial cell lattice and geometric obstacles/road boundaries. No posted speed-zone or signal constraints in search. Exact compatible axial prefix labels; Euclidean edge cost and admissible reverse Bellman heuristic. A linear feasibility witness produces piecewise controls; no smoothing. Rejection on invalid or budget-exhausted search. SUMO safety remains enabled during execution. |
| Frenet sampling | Nine declared time-polynomial samples with bounded control integration and analytic segment validation, using the current-frame view. No CommonRoad/Frenetix dependency or claim of author-version Frenetix equivalence. |

The first A* empty-road test exposed an incompatible pairwise path (saved LP status), and invalid Frenet candidates could raise. Both regressions passed after compatible-prefix search and candidate rejection. Compact RDF storage omits unqueried history only; exact native ego and trajectory equivalence against full export passed.

The ledger fixes trial seeds, initial-speed variation, background-speed jitter and construction-position jitter before dispatch. Every method receives the same scene for a given seed. Full-route duration is derived from route length and actual initial speed; process wall timeout is a separate failure guard. Atomic checkpoints retain failed trials and block accidental source/spec mixing.

Rates use strict arrivals with zero collision events and supported-rule violations, plus collision-free arrivals separately. Wilson intervals exclude blocked cells; failed attempted runs stay in the denominator. Bootstrap means report valid n, and p50/p95/p99 describe per-replan times. Minimum clearance is measured between axis-aligned front-bumper footprints. SUMO has no authoritative intervention counter in this adapter: the exact count is null, and the independently named tracking-deviation proxy is available. No proxy is presented as a real intervention count.

## Native adapter smoke

| Method | Seed | Status | Feasible fraction | Wall seconds |
|---|---:|---|---:|---:|
| KARS | 10000 | DONE | 1.0 | 2.040060 |
| RS | 10000 | DONE | 1.0 | 1.931123 |
| ASTAR | 10000 | DONE | 1.0 | 1.882960 |
| FRENET | 10000 | DONE | 1.0 | 1.968682 |

These are shortened software smoke runs, not arrival trials. Fresh full Python suite: 267 tests, 0 failures; JavaScript counts are in javascript.txt. Commands, source commits and test/probe evidence are recorded in this directory and the ledger.
