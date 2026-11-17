# Part A construction diagnosis

The replay uses the archived seed-10000 default from the 86 s route, source commit e8c0ed281ffa82580cf8b9c769a8a39ebb68dc81. It is an offline diagnostic. [Per-replan replay](stop_forensics.json), [derived calculations and SUMO flags](diagnosis_summary.json), [all restrictions and continuous motions](../stage5/runtime_route_evidence.zip).

The observed ego reached its final position at 5.6 s with speed 0.011529 m/s. The first exact-zero speed sample followed at 5.7 s, with the front 1.562629 m beyond the first work-area entry. The run reached its simulated limit without arrival after 697.370 wall seconds and logged 818 collision notifications, including repeated notifications across ticks.

At 4.1 s the raw reachable graph has 2693 nodes. No terminal-viable node remains. The first empty forward layer is 2, 0.2 s after the current state. Its last candidate is rejected by both the work-area rule and the corresponding stopped-truck occupancy. From 5.1 s, those rules reject the root itself. The same condition persists at the recorded standstill replans through 85.1 s. Removing either duplicate source alone leaves the other prohibition active.

## Cause assessment

- **(a) Too late at 4.1 s.** Distance to the inflated first area is 0.554664 m. At the recorded vx=2.999472 and vy=0.269203 m/s, the lateral escape time is bounded below by 1.322313 s to the right and 1.804258 s to the left under the acceleration bounds. The calculation ignores the lateral speed limit, which can only increase these times. Even braking at -4 reaches the obstacle boundary after 0.216042 s. The braking distance is 1.124604 m. Neither lateral clearance nor a longitudinal stop can precede contact in this model.
- **(b) A feasible earlier alternative lost under the declared objective.** At the initial state, keeping the accepted longitudinal controls and setting ay=0 passes both checkers and all archived rules. Every alternative chain node belongs to the selected area corridor: True. Its viable-cell chain cost is 58.667468, compared with 41.292352 for the selected chain. The alpha values remain unchanged. The counterfactual covers the first planning horizon only.
- **(c) Standstill deadlock is observed.** The current point is already inside prohibited inflated geometry. Every reachable graph contains that initial point, so increasing the horizon alone cannot restore a legal root. The default fallback requests braking with zero lateral offset.
- **(d) Execution mismatch precedes the deadlock.** At 4.0 s the requested lateral offset is -0.187776 m and the measured next displacement is 0.000000 m. SUMO reports blocked leader/follower and overlapping flags. The requested speed is 1.425551 m/s and next observed speed 3.011529 m/s. The ego type inherits comfortable braking 2 m/s² while the planner permits 4 m/s². The flags and speed traces establish failed tracking; they do not isolate every cause of the first contact.

## Geometry and kinematic scope

The representative is Table-I small geometry (6 × 3 m). In isolation, lane 2 clears both areas without changing lanes. Figure 9 instead uses two 6 × 6 m areas. The distinction matters for a two-lane-change claim.

With the current ay and vy bounds, the minimum grid-held settled 3 m shift in the probe is 2.5 s. Two settled shifts cannot both fit inside the 3 s horizon. For a rolling-horizon route, verified constant-speed two-change witnesses exist at the registered speeds. The smallest tested speed is 3 m/s, not a global minimum over arbitrary maneuvers. [Kinematic definitions and witnesses](kinematics.json).

These minima require the stated lane-center settling and constant-longitudinal-speed conditions. They are not universal minimum distances when braking, partial lane overlap, other traffic or moving obstacles are allowed.

## Reconstruction variants

The fixed list is default, 60-step horizon, added 0.25 m inflation, ay bound 1.5, and validated continuation of a previous maneuver. Calibration uses seed 11000. Evaluation uses seed 12000, with the default preserved as primary. [Protocol](variants_protocol.json), [calibration](variants_calibration.json). The selected 60-step horizon and the default were both evaluated on the disjoint seed. Neither cleared the first work area; the selected variant avoided recorded collision and rule violations in this one held-out scene. See the attempt table below.

| split | variant | attempt | status | simulated_seconds | raw_lane_boundary_crossings | work_areas_cleared | arrived | collision_events | wall_seconds | previous_maneuver_commands |
|---|---|---|---|---|---|---|---|---|---|---|
| calibration | default | construction_variants | FAILED | 86.0 | 1 | 0 | False | 818 | 341.4597680000006 | 0 |
| calibration | horizon60 | construction_variants | CENSORED | 53.0 | unavailable | unavailable | unavailable | unavailable | unavailable | unavailable |
| calibration | extra_inflation0p25 | construction_variants | FAILED | 86.0 | 1 | 0 | False | 818 | 343.0474422000116 | 0 |
| calibration | lateral_ay1p5 | construction_variants | FAILED | 86.0 | 0 | 0 | False | 821 | 296.4357896000147 | 0 |
| calibration | safe_previous_maneuver | construction_variants | FAILED | 86.0 | 1 | 0 | False | 818 | 299.8608401999809 | 2 |
| calibration | horizon60 | construction_variants_wall_retry | FAILED | 86.0 | 3 | 0 | False | 0 | 2641.759331199981 | 0 |
| evaluation | default | construction_variants | FAILED | 86.0 | 1 | 0 | False | 812 | 161.02638429997023 | 0 |
| evaluation | horizon60 | construction_variants | FAILED | 86.0 | 0 | 0 | False | 0 | 1254.6840578999836 | 0 |

Raw lane-boundary counts can include moves across multiple lanes or returns before an obstacle. Work-area clearance is reported separately. The registered selection rule stays unchanged.
