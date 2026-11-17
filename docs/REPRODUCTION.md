# KARS research reconstruction

This branch reconstructs the published KARS pipeline in SUMO. It does not reproduce the authors' exact scenes, settings, baseline revisions or numerical outcomes. The city demo and legacy planners remain separate.

| Paper scope | Current evidence |
|---|---|
| III, Eq. 1–10: traffic knowledge | Typed RDF facts, GeoSPARQL geometry and operational restriction queries. This is not unrestricted OWL reasoning. |
| IV, Eq. 11–25: dynamics, offline/online reachability and adjustment | Four-state model, cached axial cells, graph viability and space/speed/time restrictions. Graph viability does not certify every continuous state. |
| IV, Eq. 26–31: corridors, cost and trajectory | Geometric DP, corridor revision, both Eq. 29 readings, and joint-dynamics optimization. Direct QP selected by recorded solver rejections; SQP/hybrid remain available. |
| V-A: static | Scenario caps are effective. The two higher limits still give the same measured speed profile. |
| V-B: construction | Plan-only alternatives and actuator tracking were verified. The two-lane-change result remains unreproduced. Large dimensions are ambiguous. |
| V-C: dynamic | Matched signal windows and the braking-intent ablation were measured. Published anticipation and comfort advantages were not reproduced in these scenes. |
| Full-route campaigns | Blocked by measured wall time. Pending trials are not failures or successes. Frozen attempt records and commands are available. |

- [Resume ledger and registered protocol](reproduction_20261103/LEDGER.md)
- [Completion checklist and section closure counts](reproduction_20261103/CHECKLIST_FINAL.md)
- [Part B checkpoint](reproduction_20261103/partB/CHECKPOINT.md) and [rerun aggregate](../results/aggregate/historical_reruns.json)
- [Construction stop diagnosis and calibration variants](reproduction_20261103/partA/DIAGNOSIS.md)
- [Optional communication, pedestrian and checker investigations](reproduction_20261103/partD/INVESTIGATIONS.md)
- [Missing author information and prepared questions](reproduction_20261103/MISSING_INFORMATION.md)
- [Historical formula audit](reports/KARS_FORMULA_USAGE.md) and [historical limits](reports/KARS_REPRODUCTION_LIMITATIONS.md)
- [End-to-end follow-up, timings and PowerShell commands](reproduction_20261103/stage5/FOLLOWUP.md)
- [Runtime equivalence, continuous verification and route checkpoint](reproduction_20261103/stage5/RUNTIME_VALIDATION.md)
- [Offline output gallery](OUTPUT_GALLERY.html)
- [Stage 2 report](reproduction_20261103/stage2/STAGE2.md) and [Stage 2b report](reproduction_20261103/stage2b/STAGE2B.md)
- [Stage 2c: solver, intent and actuation](reproduction_20261103/stage2c/STAGE2C.md)
- [Stage 3: parameters](reproduction_20261103/stage3/PARAMETERS.md) and [calibration/evaluation](reproduction_20261103/stage3/STAGE3.md)
- [Stage 4: matched methods and metrics](reproduction_20261103/stage4/STAGE4.md)
- [Stage 5: attempted and pending runs](reproduction_20261103/stage5/STAGE5.md)
- [Stage 6: published comparison](reproduction_20261103/stage6/COMPARISON.md), [performance and validation](reproduction_20261103/stage6/STAGE6.md), [claim audit](reproduction_20261103/stage6/CLAIM_AUDIT.md)
- [Stage 7: organization and verification](reproduction_20261103/stage7/STAGE7.md)
- [Per-condition aggregates](../results/aggregate/reference5.json) and [measured diagnostic profiles](../results/figures/reconstruction_profiles.png)
- [New reduced-pass aggregates](../results/aggregate/reduced_next.csv), [signal-window aggregates](../results/aggregate/signal_windows.csv), [lead-window aggregates](../results/aggregate/lead_diagnostic_next.csv), and [gallery-window aggregates](../results/aggregate/gallery_next.csv)

Use the pinned Python requirements below with an external SUMO installation. Set SUMO_HOME if the executable is not on PATH. Node.js is required for the browser tests. The portable smoke is a synthetic integration check; it does not require the downloaded NGSIM CSV.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r docs/reproduction_20261103/stage6/requirements-pinned.txt
.\.venv\Scripts\python.exe tools/reproduce.py --smoke
.\.venv\Scripts\python.exe -m pytest -q
node --test (Get-ChildItem -LiteralPath tests -Filter '*.test.mjs').FullName
```

```powershell
python tools/probes/build_research_cache.py
python tools/reproduce.py --reduced --campaign reference5_v2
python tools/reproduce.py --full --campaign reference15
```

Reduced requests five trials per cell and full requests fifteen. Scientific failures remain in rate denominators. Wall-censored runs, worker errors and pending slots are separate. Reusing an ID requires identical source and trial specification. The original `reference5` campaign is frozen at the commit recorded in its protocol. Corrected specifications use a fresh campaign ID. The entry point supports `--conditions`, `--workers` and `--timeout`. Only initial rows from the portable, source-hashed snapshot are used. Subsequent background motion is IDM/MOBIL.

See [city instructions](../START_HERE.md) for the browser demo.

The optional conservative checker, infrastructure channel and fallback reconstruction are explicit sensitivities. Perfect infrastructure observation, the legacy checker and the braking fallback remain the primary configuration. Their settings can be supplied to a labeled trial through a JSON file.

```powershell
New-Item -ItemType Directory -Force -Path outputs | Out-Null
@{segment_checker='conservative'} | ConvertTo-Json | Set-Content outputs/conservative_checker.json
python tools/campaigns/one_trial.py static_30 --window 0.2 --campaign my_checker_trial --overrides outputs/conservative_checker.json
python tools/campaigns/checklist_diagnostics.py nominal --campaign my_nominal_trial --workers 1
python tools/campaigns/checklist_diagnostics.py lead_binding --campaign my_lead_trial --workers 1
python tools/campaigns/checklist_diagnostics.py native --campaign my_native_trial --workers 1
```

Existing campaign IDs resume only their matching recorded specification and source. The scenario diagnostics preserve their short-window scope.
