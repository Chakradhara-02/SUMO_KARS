# Stage 0 checkpoint

Measured 2026-11-02 on research-reproduction. Seed 1211 for baseline fixtures.

0.1 CONFIRMED: baseline effective caps at (70,-4.8) were [16.0, 16.0, 8.333333333333334]. Corrected values are [22.22222222222222, 16.666666666666668, 8.333333333333334]. The default road cap is now configurable.

0.2 Default emergency_relax_infrastructure was already false. Campaigns now force false, and native plans/metrics record would-trigger events without dropping rules. Campaign occurrence counts remain to be measured; no campaign has run in Stage 0.

0.3 CONFIRMED: previous run_manifest signature was (folder, ids=None, duration=8.0, trials=15). Default timeouts now use route remaining length / initial speed * 1.5 + 30 seconds. Per-condition timeouts are recorded in stage0.json and campaign manifests. Explicit reduced smoke durations remain available and count non-arrivals as failures.

0.4 CONFIRMED: aggregate_runs pooled conditions without CIs, planning percentiles or clearance. That change is intentionally deferred to Stage 4.

Validation: python -m pytest tests/test_research_campaign_guards.py -q: 5 passed. Baseline was rerun using the previous ZIP source snapshot; the command and full evidence are recorded in baseline.json and the follow-up Stage 1 runner.

Stop checkpoint: Stage 0 implementation complete except campaign occurrence measurements and Stage 4 aggregation, which remain explicitly pending. Next: Stage 1.