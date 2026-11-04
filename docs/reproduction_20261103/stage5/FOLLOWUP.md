# Stage 5 end-to-end follow-up

This records the earlier bounded pass. See the [runtime follow-up](RUNTIME_VALIDATION.md) for the updated censoring policy and subsequent measurements.

The five-trial design requested 500 slots across 25 conditions and four methods. Twelve slots ran, all hit the wall limit, and 488 remain pending. Neither the five-trial nor the fifteen-trial scale was achieved. The original 460-slot campaign remains separate, with 16 failed and 444 pending. The [offline gallery](../../OUTPUT_GALLERY.html) lists each original failure and each new attempted slot.

## Baseline and provenance

Started from `fd4b5088061e73d1ae4ccd465dc9188657739a23` on `research-reproduction`. The preceding commits were `b93f944`, `4bf73d3`, `6433bc0` and `11f137b`. The checkout already contained a modified `sumo/network/road.net.xml` and untracked `Start_Simulation.cmd`, `kars/research.zip` and `setup.ps1`. These local files were preserved. The tracked network difference was confined to generated header metadata.

Python 3.10.11, SUMO and TraCI 1.28.0, Node.js 24.16.0, NumPy 2.2.6, SciPy 1.15.3, RDFLib 7.6.0, Shapely 2.1.2, OSQP 1.1.3 and pandas 2.3.3. The synthetic integration smoke exited successfully in 11.371 seconds measured by PowerShell. Planner math and safety settings were preserved. The NGSIM-derived reference uses initial observations and IDM/MOBIL background motion.

## Full-route limits and profile

The simulated duration is `ceil(1.5 × remaining route distance / perturbed initial speed + 30 s)`. A finished simulation without arrival is recorded as failed, with a stationary suffix where applicable. A wall timeout preserves the last simulated timestamp when available and leaves arrival unknown. The bounded reduced batch had a 90-second wall limit per trial and took 92.94 seconds overall. Its first three green-to-red conditions each ran four methods at seed 10000, with simulated limits of 156 seconds. A*, KARS and RS reached 2.0 simulated seconds in each condition. Frenet reached 10.8, 10.3 and 10.8 seconds respectively.

| Workers | Batch wall seconds | Total simulated seconds | Simulated seconds per wall second |
|---:|---:|---:|---:|
| 1 | 45.54 | 10.3 | 0.226 |
| 2 | 45.72 | 11.4 | 0.249 |
| 4 | 45.68 | 16.9 | 0.370 |
| 12 physical cores | 47.25 | 27.6 | 0.584 |

These were bounded NGSIM-small KARS construction runs with different subsets of matched-design seeds and concurrent local workload. Every worker timed out. Twelve workers advanced the most aggregate simulation time under these conditions, so the reduced batch used twelve. The pilot does not estimate full-route completion throughput. [Scaling records](scaling_next.json)

The cProfile run targeted the full 234-second construction route. The 90-second cooperative wall budget stopped it at 4.2 simulated seconds and 91.63 wall seconds with five replans and no arrival. Planner stage sums per replan had p50/p95/p99 of 5,066/5,981/6,110 ms under instrumentation. Mean recorded stage times in ms were knowledge 1,143, projection 456, adjustment 461, area generation 472, corridor search 3, DP 398, merging 66 and trajectory solve 72. The profiler recorded 54.08 cumulative seconds in 47 restriction extractions, including 53.32 seconds in their SPARQL calls. Restriction extraction runs outside replans too. Cumulative times overlap and profiling adds overhead. [cProfile excerpt](construction_profile.txt)

## Results and commands

- [Original full-route aggregate](../../../results/aggregate/reference5.csv) and [new reduced aggregate](../../../results/aggregate/reduced_next.csv). Attempted failures enter the success denominator. Timing and mean fields stay empty when unavailable. Pending cells are marked `not run`.
- [Signal windows](../../../results/aggregate/signal_windows.csv), [lead windows](../../../results/aggregate/lead_diagnostic_next.csv) and [representative windows](../../../results/aggregate/gallery_next.csv) are separate diagnostic tables. One seed per cell supports paired descriptions. A degenerate bootstrap interval from one observation does not establish population uncertainty.
- [Paired restriction diagnostics](diagnostic_summary.csv) and [per-replan restrictions, trajectories and speeds](diagnostic_next.json). The comparison tests sampled points against the opposite run's archived event constraints. Record differences alone do not establish a change in admissible sets. Sample checks leave continuous binding and causation unresolved.

From the repository root in PowerShell, launch the dashboard and open its URL in the browser. The launcher served HTTP 200 on port 8793.

```powershell
python launch_city.py --port 8793 --no-browser
```

Open `http://127.0.0.1:8793/?view=city`. The following native GUI commands ran as 0.2-second smoke checks. Construction initially returned a TraCI disconnect and passed on retry under the separate campaign ID shown. These runs verify launch and stepping.

```powershell
python tools/campaigns/one_trial.py static_30 --window 0.2 --gui --campaign gui_next
python tools/campaigns/one_trial.py construction_ngsim_small --window 0.2 --gui --campaign gui_retry_next
python tools/campaigns/one_trial.py red_to_green_3 --window 0.2 --gui --campaign gui_next
python tools/campaigns/one_trial.py green_to_red_3 --window 0.2 --gui --campaign gui_next
python tools/campaigns/one_trial.py lead_braking_1 --window 0.2 --gui --campaign gui_next
python tools/campaigns/one_trial.py static_30 --window 0.2 --campaign rerun_next
```

The last command ran headlessly. The bounded campaign and profiler commands were:

```powershell
python tools/reproduce.py --reduced --campaign reduced_next --max-slots 12 --workers 12 --timeout 90
python tools/campaigns/profile_route.py --wall 90
python tools/reports/output_gallery.py
```

The gallery uses archived selected-cell centers and the selected trajectory for the corridor view. Full continuous corridor boundaries were not serialized in these runs.

All 20 signal, eight lead, and 28 representative windows produced diagnostic outputs. Across the 14 event pairs there were 84 matched replans and 84 differing serialized restriction records. The selected plan differed once, for red-to-green at 6 seconds. Its maximum measured speed gap was 0.011725 m/s. The other 13 speed pairs matched exactly. There were zero sampled opposite-view event violations and zero tracking deviations in either method. This is evidence for largely nonbinding event information in these windows. The single changed selection cannot be attributed to a particular restriction from this probe. There was no measured evidence of SUMO overriding the selected plan.

## Repository layout and city comparison

[Tracked file inventory](../stage7/tracked-files.txt). Runtime products under `results/raw`, the offline cache and Python bytecode are ignored. Aggregates and figures are tracked. No files were moved or deleted, and the workspace scan found no `*_draft.py` scripts. Outside the requested layout, runtime entry points and configurations live at the root. The repository also contains `datasets/`, `notebooks/` and `simulation_ui/`, which provide the data documentation, notebook and dashboard. The four pre-existing local changes listed above remain outside this commit.

```powershell
python main.py run --scenario city --algorithm city --duration 2 --city-vehicles 20 --seed 1211 --output results/raw/city_next/after/city/1211 --no-plots
```

The rerun matched all 20 baseline samples with maximum absolute differences of 0 for timestamp, x, y and speed.

Both baseline and follow-up suites passed with 269 Python and 90 JavaScript tests. The follow-up Python log and JavaScript log are [here](pytest.txt) and [here](javascript.txt), respectively.
