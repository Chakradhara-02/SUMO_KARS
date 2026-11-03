# Stage 5: campaigns and runtime blocker

The registered five-trial first pass did not finish. Do not claim five or fifteen measurements per cell.

| Metric | Observed |
|---|---:|
| Full-route slots planned | 460 |
| Terminal failure checkpoints | 16 |
| Completed full routes | 0 |
| Pending, including interrupted slots | 444 |
| Elapsed to last checkpoint (s) | 382.631 |
| Linear projection at measured attempt throughput (min) | 183.344 |

Failure reasons: `{'per-trial wall timeout': 12, 'Connection closed by SUMO.': 4}`. Each terminal failure is retained; pending slots never enter a denominator. There is no measured completed-run mean for unavailable cells. The duplicate-actor startup error is a separate adapter defect; its pre-fix failures remain part of this frozen attempt.

Diagnostic signal windows: `{'DONE': 20}`, wall time **865.814 s**. These are separately registered, matched short windows, not completed-route trials. They supplement the figure comparison; they do not fill missing campaign slots or inflate denominators. Braking/static/construction closeout data likewise remain diagnostic.

The original source/configuration is recorded in reference5_protocol.json and each checkpoint. A resume at that exact source skips terminal checkpoints. A corrected or optimized source uses a new campaign ID. The publication comparison uses separate prefixes and per-method metadata. No relaxed rule, replay or post-hoc parameter selection was used.
