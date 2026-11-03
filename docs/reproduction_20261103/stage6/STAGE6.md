# Stage 6: comparison, performance and audit

[Published-versus-measured tables and figures](COMPARISON.md) preserve unavailable results. [Claim audit](CLAIM_AUDIT.md) distinguishes current evidence from historical results. No exact reproduction claim.

All 10/10 signal pairs share route hashes. 9 have exactly identical executed x/speed arrays; largest speed difference is 0.0117249037 m/s. These short runs are not full-route outcomes.

Native cProfile: the short full-horizon diagnostic spent 45.639 s cumulatively in restriction extraction within 93.4389 s in the native adapter. Times include profiler overhead and concurrent load and are not additive across nested calls. The standalone 30/60-step profiles, commands and stage splits are in `reprofile.json` and the profile text. The loaded 60-step construction fixture exhausted its continuous-witness budget; it is recorded as a failure.

The optimized path caches immutable axial translations/clips using exact floating keys and skips geometry calls for empty bounding-box masks. The frozen source comparison checks ordered raw WKB geometry, time/edge records, restrictions, DP and accepted controls. No collision, feasibility or rule check was relaxed.

| Steps | Exact equality | Warm projection before / after (ms) | Warm adjustment before / after (ms) |
|---|---|---|---|
| 30 | True | 167.7094 / 216.8228 | 197.1460 / 209.2756 |
| 60 | True | 3128.2592 / 2028.0513 | 4315.4697 / 3627.1913 |

Cold measurements are in the JSON. Mixed timings do not support a blanket speedup or a real-time claim.

Same frozen timed-out KARS scene, one-worker recheck with the original deadline: **FAILED**, 180.332 wall seconds, last progress `{'state': 'running', 'time': 44.4}`. This is separate from the original denominator.

Synthetic startup repair: before `Connection closed by SUMO.` due duplicate legacy placeholder IDs; after **DONE** in the same shortened scene. Ego dimensions now use an ego-only type. The initial conditions of the prior NGSIM runs are unchanged.

Fresh pinned Python environment: **269 tests**, 0 failures, 0 errors. Reduced native command pass: True. JavaScript output is adjacent. The full Python suite is also the pre-organization baseline; the city demo receives its own before/after check. External SUMO is retained and identified by the run manifest.

Published table values and the supplied PDF digest are recorded separately from local estimates. All settings used in the comparisons were frozen; geometry caching and the startup repair do not tune the published outcomes.
