# Runtime validation and route checkpoint

The comparison uses the reconstructed IDM/MOBIL traffic model with NGSIM-derived starting scenes. The runtime change reuses the existing SPARQL queries, a single joined graph per extraction, and the same semantic result for planning and compliance on replan ticks. The next tick rebuilds the frame. SUMO safety modes, planning constraints and solver settings are preserved.

## Runtime and equivalence evidence

The controlled fixtures use seed 10000, a two-second simulated window, and `PYTHONHASHSEED=0`. The baseline source was loaded from `c156188` with the same archival instrumentation. Exact checks passed for ordered and canonical restriction records, chains and their selected cells, feasibility and fallback decisions, and terminal status. Motion, corridor, objective and primal residual checks passed at the registered tolerances. Corridor vertex coordinates use the absolute geometry tolerance. The first comparison across separate uncontrolled Python hash seeds gave different row orders but identical canonical records, chains, and executed paths. The fixed-hash rerun resolved the row-order difference. [Full SHA-256, source fingerprints and per-stage timings](runtime_equivalence.json)

| Fixture | Baseline wall s | Candidate wall s | Baseline sim s/wall s | Candidate sim s/wall s | Shared plan SHA-256 prefix |
|---|---:|---:|---:|---:|---|
| Static 30 | 9.19 | 8.09 | 0.218 | 0.247 | 8d06590d200e |
| NGSIM construction small | 36.25 | 46.08 | 0.055 | 0.043 | 6012ef83da3f |
| Red to green, 6 s | 56.08 | 55.42 | 0.036 | 0.036 | 909b10061c16 |
| Lead braking, 1 s | 70.79 | 79.41 | 0.028 | 0.025 | 582866da6b67 |

These individual wall measurements include other workload and do not establish consistent speedup. Separate full-route-targeted construction attempts under a nominal 90 s cap advanced 5.2 s in 90.88 s without profiling, 2.3 s in 91.45 s with cProfile, and 11.6 s in 90.54 s with the candidate and no profiler. The runs stopped at different simulated times. That difference in workload and concurrent work precludes a clean estimate of the profiler overhead. The baseline cProfile attributed 51.67 cumulative seconds to the SPARQL queries over its recorded prefix.

An alternating eight-pair benchmark on one archived construction frame measured median restriction extraction of 208.84 ms before and 183.19 ms after, a 12.3% reduction for that operation. The ordered records agreed. [Extraction benchmark](runtime_extraction.json), [profile summaries and hashes](runtime_profiles.json), [baseline cProfile excerpt](runtime_profile_baseline.txt).

## Continuous check scope

`segment_valid` partitions a constant-acceleration segment at roots of the polygon supporting lines and at restriction time and longitudinal-speed boundaries. It evaluates the endpoints and interval midpoints. For a moving restriction it subtracts the recorded obstacle translation, including constant acceleration, before computing the intersections. Polygon interior rings and multipolygon components participate. The inputs to this check are point motion, preinflated restriction geometry, time and speed intervals, and the recorded control for the segment.

This is analytical event-partition validation in floating point. Its intended scope is polygonal geometry and piecewise-constant controls. Root tolerances, near-tangent or degenerate geometry, and the numerical speed tolerance limit the guarantee. It does not certify oriented body geometry, nonquadratic obstacle motion, input uncertainty or the executed SUMO path. The same mechanism tests a spatial obstacle, a thin lane marking, a red stop area with a time window, stop and yield areas, a speed zone and an accelerating vehicle. [Category tests](../../../tests/test_research_segment_categories.py)

A direct probe found a blind spot. With initial speed zero, longitudinal acceleration 1 m/s², a cap of 0.5 m/s and a time window [0.5, 0.500000015) s, the checker returned valid. At 0.500000012 s the vehicle is inside the polygon and above the checker's own speed threshold. The speed root is placed at the nominal cap, whereas the membership test adds 1e-8 to the cap. That gap means the numerical checker is not a conservative certificate even for its modeled segment class.

The archived `continuous_corridor` is the selected planning area by layer. `continuous_motion` contains the state and control for each quadratic segment. The archived restrictions are the inflated definitions seen by the planner. The legacy plans lacked lateral velocity and lateral control, so a bit-for-bit continuous recheck of those historical plans would require a rerun.

## Route outcome policy

The posted speed on each routed edge and remaining distance give the reference time. Add a registered 30 s delay allowance. Arrival is the SUMO destination event. A finished trial at the simulated limit with no arrival is an observed non-arrival. An external wall kill or cooperative wall stop is computationally censored. Worker or simulator errors are separate and excluded from scientific rate denominators. The planner has no separate wall-clock deadline per replan. Existing solver limits were preserved.

The original 460-slot campaign had 12 computationally censored trials, four SUMO connection failures and 444 unexecuted slots. The next 500-slot pass had 12 computationally censored trials and 488 unexecuted slots. These are two historical attempts. Their diagnostic windows do not contribute to full-route rates.

[Individual triage and rerun status](runtime_triage.csv). [Original aggregate with corrected denominators](../../../results/aggregate/reference5.csv). [Later bounded aggregate with corrected denominators](../../../results/aggregate/reduced_next.csv).

## Construction prefix and signal witness

The separately wall-stopped optimized construction prefix had one inbound lane-index transition and 74 reported collision events. These are event counts, which can repeat across steps during one physical contact. At the last stationary sample at 11.6 s, the ego front was at x=126.563 m, 1.563 m past the first work-area boundary, and the planner reported no terminal-viable reachable set. The earlier baseline prefix already had collision events. This establishes a feasibility failure at the observed stop. It leaves the cause of the first contact and the eventual route outcome open. [Construction prefix](construction_prefix.json)

### R7(a) checkpoint

The seed-10000 KARS representative reached the 86.0 s simulated limit in 697.37 wall seconds, or 0.123 simulated s per wall s. It did not arrive and was not wall-censored. SUMO first reported contact at 4.2 s, after fallback was already active at 4.1 s. The ego transitioned from lane 2 to lane 3 at 3.0 s, stopped at 5.6 s with its front 1.563 m past the first work-area boundary, and remained there through 86.0 s. The planner reported no terminal-viable reachable set at the stop. There were 820 fallback samples, 10 tracking-deviation samples, and 818 SUMO collision events. The event counter can repeat while vehicles are in contact. The evidence establishes the feasibility failure at the stop and does not identify the cause of the earlier lateral tracking discrepancy. Two lane changes were not observed.

The 86 replan timings had p50/p95/p99 of 717/1,385/14,131 ms. The run used one worker and wrote about 11.0 MB of raw evidence. For this single observed route, strict success and collision-free arrival were both 0/1 (Wilson 95% CI 0–0.793). There are zero completed matched route pairs for this checkpoint, so no paired interval or discordant-pair test is available. The worker-count pilot, 28 historical retries, and five- and fifteen-trial campaigns remain pending at this checkpoint. The measured duration supports a scientific non-arrival in this scene and does not establish campaign throughput. [Representative checkpoint](construction_representative.json), [single-route aggregate](../../../results/aggregate/runtime_representative.csv), [raw route and signal evidence ZIP](runtime_route_evidence.zip).

In the original red-to-green 6 s witness, the one differing replan is at t=5.1 s. KARS had a red stop restriction expiring at 6.0 s, whereas RS held the same stop geometry without an expiry. Both selected 61-cell chains. The final cell center x was 495.928 m for KARS and 493.928 m for RS. The optimized trajectories ended at x=490.943 m and x=489.641 m respectively, short of the stop area's x=495 m boundary. Other records also differ between the forecast and current-frame views, so this trace alone cannot identify the signal as the sole cause of the chain change. [Both archived restriction sets and chains](signal_selection_witness.json)

The archived-motion rerun produced six checkable replans and zero binding cases. Each plan passed the opposite view's modeled signal rule under `segment_valid`. This is evidence for signal information present but nonbinding on the selected trajectories in this fixture. The registered distance sweep and the lead-braking continuous check remain unexecuted. [Per-replan results](continuous_signal_witness.json)

## Reproduction commands

```powershell
$env:PYTHONHASHSEED = '0'
foreach ($case in 'static_30','construction_ngsim_small','red_to_green_6','lead_braking_1') {
    python tools/campaigns/equivalence_fixture.py $case gate_control_old --baseline-revision c156188
    python tools/campaigns/equivalence_fixture.py $case gate_control_new
}
python tools/reports/runtime_equivalence.py
python tools/campaigns/profile_route.py --no-profile --wall 1200 --campaign runtime_representative
python tools/reports/construction_outcome.py results/raw/runtime_representative/construction_ngsim_small/KARS/10000 --output docs/reproduction_20261103/stage5/construction_representative.json
python tools/reports/continuous_binding.py continuous_signal_witness --output docs/reproduction_20261103/stage5/continuous_signal_witness.json
```

The next preregistered benchmark command, pending at the checkpoint:

```powershell
python tools/campaigns/route_scaling.py results/raw/runtime_representative/construction_ngsim_small/KARS/10000/checkpoint.json
```

## Validation

Python 3.10.11, SUMO and TraCI 1.28.0, Node.js 24.16.0, NumPy 2.2.6, SciPy 1.15.3, RDFLib 7.6.0, Shapely 2.1.2, OSQP 1.1.3 and pandas 2.3.3. The final suite passed 277 Python and 90 JavaScript tests. The 20 city samples at seed 1211 matched the baseline exactly in timestamp, x, y and speed. The native smoke passed. [Python log](runtime_pytest.txt), [JavaScript log](runtime_node.txt), [city comparison](runtime_city.json).
