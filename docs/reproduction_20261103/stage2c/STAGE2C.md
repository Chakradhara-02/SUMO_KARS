# Stage 2c measured closeout

All measurements below were run in this session; seed 1211. Commit and commands are in summary.json, solver/command.json, native trial inputs and the ledger. No exact reproduction claim.

Primary solver: direct OSQP. Fresh full-fixture rejection counts: {'osqp': 0, 'slsqp': 3, 'hybrid': 0}; 66 combinations. Criterion was registered before execution. The paper names SQP; choosing a certified convex-QP solver is a documented implementation deviation, not recovery of the authors' solver. Other solvers remain selectable. The default-switch test failed before the change. Numerical differences from changing the default are intentional; no objective or bound changed.

## Actuation

| Mode | RMS tracking error (m) | Maximum error (m) | maxSpeedLat | lcAccelLat | Alignment |
|---|---:|---:|---:|---:|---|
| default | 0.079012707 | 0.673464235 | 1.0 | 1.00 | center |
| aligned | 0.027069004 | 0.251738589 | 3.0 | 2.00 | center |

The switch `paper_consistent_actuation: true` clones the ego type only, aligns lateral speed and acceleration magnitudes with planner bounds, and uses center alignment. Sublane resolution stays 0.2 m. Speed mode 31/lane-change mode 512 and collision protections remain enabled. Background types are unchanged. This is a reconstruction choice, not a recovered paper controller. Errors are target y minus next-step observed y over all response samples. Lower tracking error would not by itself establish reproduced lane changes. Full native outcomes are in summary.json.

## Braking intent binding

Binding criterion: minimum lead-rear minus ego-front clearance <=1e-6 m. Minimum is checked analytically over relative quadratic motion, splitting at onset/release/stop and each trajectory interval. Positive longitudinal clearance alone excludes collision regardless of lateral offset. Every queried restriction (including acceleration), distance, onset and before/after chosen trajectory is saved under intent/.

| Onset | No-intent binding horizons | Intent binding horizons | Intent minimum clearance (m) | Max ego speed delta (m/s) |
|---|---:|---:|---:|---:|
| 1 | 0 | 0 | 18.638266990 | 0.000000000 |
| 2 | 0 | 0 | 22.638266990 | 0.000000000 |
| 3 | 0 | 0 | 26.638266990 | 0.000000000 |
| 4 | 0 | 0 | 29.513600000 | 0.000000000 |

The original 35 m front-to-front gap, six-second horizon and chosen decelerating trajectory leave the lead restrictions nonbinding when the table reports positive clearance. No gap, timing, weight or horizon was changed to force an advantage. Absence of a measured benefit remains a failure to reproduce advance avoidance, even though message extraction is operational.

Static profiles: fresh 80/60 maximum speed difference 0.0 m/s; 80/30 difference 2.7747930314784117 m/s. Preserve the 80/60 result as inconsistent with the requested Fig.8 distinction. No objective/constants were changed to manufacture separation.

Full Python/JavaScript test logs and XML are adjacent. Stage 3 follows only after this checkpoint.
