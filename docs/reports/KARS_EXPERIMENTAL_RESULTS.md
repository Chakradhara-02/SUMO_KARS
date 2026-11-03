> **Historical checkpoint.** Claims and measurements below belong to their recorded source. See the [current ledger](../reproduction_20261103/LEDGER.md) and [Stage 2c closeout](../reproduction_20261103/stage2c/STAGE2C.md) for the current solver and run status. Do not treat earlier coverage scores as reproduction accuracy.

# Measured evidence and paper comparison

Reference: Chen et al., *Traffic-Knowledge-Augmented Path Planning for Autonomous Vehicles in Internet of Things*, IEEE IoT Journal 12(23), DOI 10.1109/JIOT.2025.3613790. Paper values below were read from supplied PDF Table I, page 51448. They are reference values, never generated outputs.

| Paper Table I | KARS passes | KARS mean speed (m/s) | This repository |
|---|---:|---:|---|
| Small, 6 x 3 m | 15/15 | 14.8840 | Synthetic condition manifest; no matched 15-trial result |
| Medium, 8 x 4.5 m | 14/15 | 14.6859 | Synthetic condition manifest; no matched 15-trial result |
| Large, printed 6 x 3 m | 12/15 | 14.5664 | Blocked by repeated dimensions and missing author scene |

Tables II-IV and Figures 13-16 compare full signal/braking episodes with independent RS; local short integration tests do not reproduce those comparisons. An error percentage or claimed improvement would be invalid without matched episodes and baselines.

## Actual local runs

All rows end at a duration limit, have no arrival, and have `exact_paper_reproduction=false`. Zero recorded collisions in a short run is not proof of safety or successful completion. RMS/jerk are measured SUMO values. Historical rows have different source hashes/configurations; no controlled before/after performance claim is made across them.

| Output folder under outputs/ | Duration / horizon | Feasible fraction | Collision / rule samples | Fallback samples | Mean speed m/s | ax RMS m/s2 | Peak jerk m/s3 |
|---|---|---:|---|---:|---:|---:|---:|
| research_smoke_static | 2 s / 30 x .1 s | 1 | 0 / 0 | 0 | 8.313709 | 1.642650 | 35.241140 |
| research_condition_witness/static_30kmh | 2 s / 30 x .1 s | 1 | 0 / 0 | 0 | 12.928019 | 3.220270 | 59.908862 |
| research_60step_isolated/red_to_green_1s | .3 s / 60 x .1 s | 1 | 0 / 0 | 0 | 9.800000 | 1.632993 | 20.000000 |
| research_60step_linearpass/red_to_green_1s | .3 s / 60 x .1 s | 1 | 0 / 0 | 0 | 9.800000 | 1.632993 | 20.000000 |
| ngsim_multi_centered/run | 1.2 s / 6 x .2 s | .833333 | 0 / 0 | 1 | 7.255971 | .377406 | 5.296048 |
| ngsim_multi_tiebreak/run | 1.2 s / 6 x .2 s | 1 | 0 / 0 | 0 | 7.242467 | .338484 | 3.761671 |

The 60-step row validates a solve, not a signal transition: it ends before the 1-second switch. Separate native integration tests run through actual signal/braking onset and assert measured state/timing plus nonzero feasible planning. The six-step NGSIM row is an adapter smoke test, not paper horizon validation. It seeded two eligible source participants, recorded one incompatible participant exclusion, and issued six background model commands.

Failures remain visible: the first static 30 km/h abstract path lacked a common dynamics witness and fell back. Compatible-prefix refinement repaired that fixture. The initial dense 60-step solve was interrupted for excessive compute; exact state elimination reduced the SQP variables. A confounded earlier dynamic fixture started above a crosswalk cap and recorded violations; controlled dynamic profiles now omit that unrelated advisory. A later initial position prevented SUMO insertion; the isolated fixture uses an earlier start. These are implementation defects found and repaired, not successful results.

## Dataset quality

Raw CSV SHA-256: `ce01bce677c20500ce1303b74bb9f8171c2bf33683e836bc5bbdae2940cdbcc0`. From 1,072,897 source records, five malformed records were quarantined and 32,440 exact duplicates removed, leaving 1,040,452 unique valid records. No conflicting composite keys remained. This counts source rows, not independent vehicles/trials. See datasets/README.md for location/timeline separation and timestamp caveats.

## Reproduce

Run from this project folder in PowerShell; raw CSV remains at the supplied external path. Long campaigns can be computationally expensive.

For a new research environment, use Python 3.10.11, `python -m pip install -r requirements-research.txt`, and install external SUMO 1.28.0 on PATH. This pins the observed core packages; a clean-environment replay has not yet been independently verified. Do not combine it with the conflicting legacy SUMO pins.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
python tools/probes/validate_reproduction.py
python -m pytest -q
node --test tests/*.test.mjs
python main.py setup --algorithm research
python tools/campaigns/research_experiments.py --manifest-only
python tools/campaigns/research_experiments.py --conditions red_to_green_1s --duration .3 --output outputs/reproduce_60step
python tools/campaigns/ngsim_dataset.py "C:\Users\srini\Downloads\export.csv" --output outputs/ngsim_validated
python tools/campaigns/ngsim_dataset.py "C:\Users\srini\Downloads\export.csv" --output outputs/ngsim_multivehicle --location peachtree --origin 1163030300 --vehicle 21 --start-frame 88 --frames 31 --section 1 --direction 2
python tools/campaigns/ngsim_sumo.py outputs/ngsim_multivehicle/selected_window --output outputs/reproduce_ngsim --duration 1.2 --steps 6 --dt .2
```

Hardware: Intel Core i5-1340P, 12 cores / 16 logical processors, approximately 16 GB RAM, Windows build 26200. Solvers: HiGHS feasibility LP, SciPy SLSQP, primary objective scaling max(1,max(abs(H))/1000), maxiter 1000, ftol 1e-13; separate lateral tie-break maxiter 500 with the same tolerance; final dynamics/bounds tolerance 1e-7 plus analytic quadratic geometry checks. Default research parameters, grid and model bounds are in research_config.yaml. Each native run saves manifest.json, plans.json, ego.csv, background_commands.csv, metrics.json, traffic.csv and knowledge.trig.

Full scientific graphs are retained once per plan. Live display samples at most 2,000 nodes and retains the selected chain; this display cap does not prune the planner. Early measured adjustment/SQP times were seconds per plan, not real time. Current per-stage timing distributions must be read from each run's research timings; no unmeasured speedup factor is claimed. Observed jitter/comfort and full campaign timing remain research work.

The latest 60-step smoke records projection 1.219 s, adjustment 5.214 s, area construction .549 s, corridor selection .00063 s, DP .927 s, merge .133 s and SQP 1.121 s, approximately 9.25 s summed stages including knowledge extraction. The earlier isolated run recorded approximately 261 s summed stages under a different source/load condition. Single-pass transition assembly and one multi-terminal reverse traversal remove repeated graph work, but these measurements are not an isolated causal benchmark and **still do not meet a .1 s real-time deadline**. The latest compact timings and manifest are in docs/research_evidence/dynamic_60step_linearpass.
