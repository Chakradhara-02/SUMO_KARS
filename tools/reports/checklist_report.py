"""Build the requested checklist and measured extension report."""
import json
import csv
from collections import Counter
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.common import commit,record,hashes
from tools.reports.aggregate import observed,is_censored

DOC=ROOT/"docs/reproduction_20261103"


def read(path,default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def part_b_report():
    checkpoint=read(DOC/"partB/CHECKPOINT.json",{})
    if not checkpoint:return
    scaling=read(DOC/"stage5/route_scaling.json",{})
    reruns=read(DOC/"partB/historical_results.json",{})
    rows=reruns.get("rows",[])
    text="# Part B checkpoint\n\n"
    text+=f"Source commit: `{checkpoint['commit']}`. The checkpoint stops before the 420-slot five-trial reference campaign and its gated 1,260-slot fifteen-trial extension. These pending designs are not measured outcomes.\n\n"
    text+="## Throughput selection\n\nA completed throughput unit is a route with an observed arrival or simulated-limit outcome, including scientific failures. Wall/RAM kills and simulator errors do not count as completed units.\n\n| Workers | Observed terminal routes | Batch wall s | Completed routes/hour |\n|---|---:|---:|---:|\n"
    for batch in scaling.get("batches",[]):
        text+=f"| {batch['workers']} | {batch['n_completed']} | {batch['elapsed_s']:.3f} | {batch['completed_per_hour']:.3f} |\n"
    text+=f"\nSelected production policy: `{scaling.get('production_selection')}` for 30-step routes; 60-step reruns use one worker to respect the measured RAM constraint. Selection uses completed throughput, with lower concurrency breaking ties. [Raw scaling batches](../stage5/route_scaling.json).\n\n"
    counts=Counter((r["status"],r.get("termination")) for r in rows)
    text+=f"## Historical reruns\n\nTerminal attempts {len(rows)}/{reruns.get('requested',28)}; observed scientific outcomes {sum(observed(r) for r in rows)}; computationally censored {sum(is_censored(r) for r in rows)}. Classification counts: `{dict(counts)}`. Every requested historical slot is retained. [Per-slot triage](runtime_triage.csv), [route-unit aggregate and paired discordances](../../../results/aggregate/historical_reruns.json), [registered rules](historical_protocol.json).\n\n"
    text+="The scientific duration is remaining routed-edge distance divided by posted edge speed plus a common 30 s delay allowance. The wall allowance comes from the scaling selection. Reaching the simulated limit without arrival is observed non-arrival. Initialization and early simulator failures are excluded from scientific rate denominators. The original 28 attempts remain archived, separate from these reruns.\n\n"
    text+="## Performance and limits\n\nThe canonical-equivalent bound-entity SPARQL candidate was slower (median 0.1145325 s original versus 0.1591285 s candidate) and was rejected. No new runtime speedup is claimed for that experiment. Failed-stage elapsed time was omitted by the old wrapper; source 7202b87 repairs it with try/finally and a regression test. Historical stage sums must not be interpreted as complete solve time; archived route and cycle wall times remain valid. [Probe](../partA/sparql_probe.json), [timing gate](../partA/measurement_gate.json), [prior accepted performance equivalence and profiles](../stage5/RUNTIME_VALIDATION.md).\n\n"
    text+="| Condition / method / seed | Simulated seconds / wall second | Peak host RAM fraction |\n|---|---:|---:|\n"
    for r in rows:
        seconds=r.get("simulated_seconds");wall=r.get("wall_seconds")
        speed=f"{seconds/wall:.6g}" if seconds is not None and wall else "unavailable"
        spec=r["spec"]
        text+=f"| {spec['condition']} / {spec['method']} / {spec['seed']} | {speed} | {r.get('peak_host_memory_fraction','unavailable')} |\n"
    stage_totals = Counter()
    counted_plans = 0
    for row in rows:
        if not observed(row) or row["spec"]["method"] != "KARS":
            continue
        spec = row["spec"]
        folder = ROOT / "results/raw" / spec["campaign"] / spec["condition"] / spec["method"] / str(spec["seed"])
        plans = read(folder / "plans.json", [])
        for plan in plans:
            timings = plan.get("research", {}).get("timings_ms", {})
            if timings:
                counted_plans += 1
                stage_totals.update(timings)
    if counted_plans:
        text+=f"\nCumulative stage time across {counted_plans} recorded KARS replans from observed historical reruns. Unlisted work, including simulator execution, is outside these timers.\n\n| Stage | Total s |\n|---|---:|\n"
        for name, milliseconds in stage_totals.most_common():
            text+=f"| {name} | {milliseconds/1000:.3f} |\n"
    text+="\nThese timings include observed host contention and are not a controlled before/after speedup estimate. The 80% host RAM ceiling can censor a run because of other applications as well as these workers. Public Frenetix installation and closest red-start initialization remain unresolved execution limitations; the larger campaign is not launched.\n\n"
    text+="[Full Python suite](pytest.txt), [JavaScript suite](javascript.txt), [city trace equality](city_comparison.json), [machine-readable stop record](CHECKPOINT.json), [raw evidence archive](checklist_evidence.zip) and [archive identity](evidence_archive.json).\n"
    (DOC/"partB/CHECKPOINT.md").write_text(text,encoding="utf-8")


def extension_report():
    data=read(DOC/"partD/extensions_summary.json",{})
    rows=data.get("channel",[])
    text="# Part D investigation and reconstruction extensions\n\n"
    text+="D1 is DONE-AS-RECONSTRUCTION. At seed 10000 the 3 s terminal velocity range is 0–12.537046 m/s. The 80 and 60 km/h prohibited sets start above that range, at 22.222222 and 16.666667 m/s. The 30 km/h set starts at 8.333333 m/s. The crossing and experimental-zone caps follow the scenario cap. The archived physical ego type also has maxSpeed=16 m/s, below both higher caps, with accel=1.5 and decel=2 m/s². These actuator limits differ from the planning bounds and explain why a distinct executed high-cap profile is not established. [All extracted sets and physical type provenance](static_caps.json).\n\n"
    text+="D2 is PARTIAL. The new four lead-braking fixtures have 0/24 matched replans where the extra lead knowledge rejects the RS plan, and the existing red-to-green-6 witness has 0/6. These are descriptive fractions within fixed scenes. The distance grid contains 20/40/60/80/120 m, all original delays and four methods. Its protocol, outcomes and any censored cells are reported separately when run. [Lead checks](lead_binding.json), [signal witness](../stage5/continuous_signal_witness.json).\n\n"
    text+="D3 is DONE-AS-RECONSTRUCTION. The legacy event-partition checker remains selectable. The optional interval checker bounds quadratic motion with outward-rounded arithmetic, treats time endpoints conservatively, expands forbidden rectangular envelopes by 1e-9 m, and rejects unresolved subdivisions. Its supports include spatial/time/speed rules, signal and stop areas, thin markings and translated constant-acceleration actors. Nonrectangular forbidden geometry uses its enclosing rectangle, and nonrectangular allowed geometry is rejected. The result is conservative for this bounded modeled representation; a formal machine-level proof and arbitrary vehicle-body motion remain outside the claim. The narrow time/speed witness passes the legacy checker and is rejected by the alternative. [Implementation](../../../kars/research/safety.py), [regression and category tests](../../../tests/test_research_extensions.py).\n\n"
    text+="D4 is DONE-AS-RECONSTRUCTION. The optional RSU-to-ego channel delays signal schedules, work-area messages and lead intent. It has configurable fixed delay, independent packet loss and publication rate. Immediate vehicle observations remain available. The primary channel is OFF. The nominal sensitivity uses delay 0.2 s, loss 0.05, rate 5 Hz and seed 13000. A separate perfect-observation graph evaluates rule compliance.\n\n"
    text+="| Condition | Lost packets | Maximum paired speed gap, m/s |\n|---|---:|---:|\n"
    for row in rows:text+=f"| {row['condition']} | {row['messages_lost']} | {row['max_paired_speed_delta_mps']:.6g} |\n"
    pedestrian=data.get("native_pedestrian",{})
    text+=f"\nD5 is DONE-AS-RECONSTRUCTION. Native SUMO persons were observed in {pedestrian.get('native_observation_samples','pending')} frames, with {pedestrian.get('protected_pedestrian_restrictions','pending')} protected pedestrian restrictions across replans. The native window is an eight-second diagnostic. Its first attempt failed after an unnecessary lane-index offset; the corrected network-index mapping completed. [Native retry protocol](checklist_native_v2_protocol.json), [outputs](extensions_summary.json).\n\n"
    text+="D6 is DONE-AS-RECONSTRUCTION. Fallback logs a takeover-request event, reason and response and exposes a flag in ego.csv. The default requests bounded braking. A separately registered variant can continue only a still-valid prior control after the conservative check and state/input-bound checks. This is a requested safe-stop response, and the measured default collision shows its limits. [Native adapter](../../../kars/research/sumo.py), [measured fault events](extensions_summary.json).\n\n"
    text+="D7 is PARTIAL. Public Frenetix 2024.1.1 and the recorded current repository revision were attempted in an isolated Windows environment. Binary resolution failed on required CommonRoad drivability-checker distributions. The backend source build failed without a Fortran compiler; the older CommonRoad source build also required CMake in the environment. The local FRENET method remains the named Frenet sampler. [Binary install](frenetix_install.txt), [source attempt](frenetix_build_install.txt), [current revision](frenetix_current_revision.txt), [current install](frenetix_current_install.txt), [dependency build](commonroad_build.txt), [public source](https://github.com/TUM-AVS/Frenetix-Motion-Planner).\n\n"
    text+="D8 is DONE-AS-RECONSTRUCTION for both Fig. 5b and the merge operation. PDF page 7 shows revision based on sub-reachable sets and quadratic trajectory optimization. The text specifies rectangular merging of adjacent sub-RSs whose accumulated DP costs differ by less than a threshold, and gives no threshold number or revision pseudocode. The implementation uses axial forward/backward convex propagation and an explicit cost threshold. Stage 3 tests thresholds 0, 0.25 and 1, both beta readings and joint weights on separate calibration/evaluation fixtures. The joint calibration spread is ax RMS 0.177810–2.042073 m/s² and terminal x 120.700849–124.815486 m. These are planning-fixture spreads. [Stage 1 evidence](../stage2c/STAGE2C.md), [parameter sweep](../stage3/results.json), [summary](prior_sweep_summary.json), [missing information](../MISSING_INFORMATION.md).\n\n"
    text+="Every short window above is a diagnostic. No arrival rate or population confidence interval is inferred from it. Commands, source commit, seeds and raw metrics are in the linked protocols and outputs.\n"
    distance=read(DOC/"partD/distance_binding.json",{})
    if distance:
        text+="\n## Distance grid\n\nCounts below describe matched replans, with the legacy numerical checker. Restriction additions and releases are shown separately. These are within-route mechanism counts.\n\n"
        attempts=read(DOC/"partD/checklist_distance_results.json",{})
        counts=Counter((r["status"],r.get("termination")) for r in attempts.get("rows",[]))
        text+=f"Recorded terminal attempts: {len(attempts.get('rows',[]))}/{attempts.get('requested','unknown')}. Classification counts: {dict(counts)}. "
        text+="The 20 m red-start cases rejected by SUMO insertion safety are initialization errors, not observed planner failures. Their requested start speed and safety modes were retained. Computational censoring is also excluded from scientific denominators. [All attempt records](checklist_distance_results.json).\n\n"
        text+="| Condition | RS plans checked | Forecast rejects RS | KARS plans checked | Current view rejects KARS |\n|---|---:|---:|---:|---:|\n"
        for case,result in distance.items():
            text+=f"| {case} | {result['n_checkable']} | {result['n_binding']} | {result.get('n_release_checkable',0)} | {result.get('n_release_binding',0)} |\n"
        text+="\n[Same-state reconstructions](distance_same_state.json) additionally derive both knowledge views from the same archived RS observation. Conservative-checker rejections include unresolved interval enclosures and are labeled accordingly.\n"
        same=read(DOC/"partD/distance_same_state.json",{}).get("rows",[])
        text+="\n| Same-state checker | Current-view accepted segments/plans checked | Forecast rejects or cannot certify | Fraction |\n|---|---:|---:|---:|\n"
        for checker in ("legacy","conservative"):
            eligible=[r for r in same if r["checks"][checker]["current_valid"] is True
                      and r["checks"][checker]["forecast_valid"] is not None]
            n=sum(r["checks"][checker]["forecast_valid"] is False for r in eligible)
            text+=f"| {checker} | {len(eligible)} | {n} | {n}/{len(eligible)} |\n"
        text+="\nA forecast with zero applicable event rules is absent from that modeled horizon. When event rules are present but cross-checks accept the trajectory, they are non-binding for that selected plan. A commanded/observed discrepancy requires the separate actuation logs before attributing the outcome to execution. Counts alone do not prove that mechanism.\n"
    (DOC/"partD/INVESTIGATIONS.md").write_text(text,encoding="utf-8")


def main():
    part_b_report()
    extension_report()
    verification=read(DOC/"stage7/package_verification.json",{})
    packed=verification.get("smoke",{}).get("result",{}).get("source_sha256")
    current = hashes()
    equivalent_package = (verification.get("workspace_source_sha256") == current
                          and verification.get("core_source_mismatches_excluding_crlf") == [])
    archive_ready=verification.get("status")=="DONE" and (packed==current or equivalent_package)
    rows=[
      ("Sec. II","IoT sensor network layer","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Optional delayed/lossy logical infrastructure channel."),
      ("Sec. II","Knowledge graph layer","DONE-AS-RECONSTRUCTION","../reports/KARS_FORMULA_USAGE.md","Typed RDF and current-frame knowledge view."),
      ("Sec. II","Ontology Eq. 1–10","DONE-AS-RECONSTRUCTION","../reports/KARS_FORMULA_USAGE.md","Implemented supported typed relations and instance validation."),
      ("Sec. II","Frame and sequence scenes","DONE-AS-RECONSTRUCTION","stage3/PARAMETERS.md","Current and historical named graph support."),
      ("Sec. II","SPARQL retrieval","DONE-AS-RECONSTRUCTION","stage5/RUNTIME_VALIDATION.md","Operational extraction and changing-graph tests."),
      ("Sec. III","Dynamics Eq. 11–13","DONE","../reports/KARS_FORMULA_USAGE.md","Tested independent-axis double integrator."),
      ("Sec. III","Offline and online RS Eq. 14–19","DONE-AS-RECONSTRUCTION","stage5/RUNTIME_VALIDATION.md","Exact axial linear propagation with a declared grid."),
      ("Sec. III","Four restriction types Eq. 20–23","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Spatial, speed, time and combined rules."),
      ("Sec. III","Propagation Eq. 24–25","DONE","../reports/KARS_FORMULA_USAGE.md","Boolean forward/backward viability."),
      ("Sec. III","Fault handling","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Logged takeover and fallback control."),
      ("Sec. III","Vulnerable road user priority","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Native SUMO pedestrian observation and protected restrictions."),
      ("Sec. IV","Corridors Eq. 26","DONE-AS-RECONSTRUCTION","stage5/RUNTIME_VALIDATION.md","Connected spatial unions with temporal area chains."),
      ("Sec. IV","Cost and DP Eq. 27–28","DONE-AS-RECONSTRUCTION","partA/DIAGNOSIS.md","Declared weights and a measured losing feasible alternative."),
      ("Sec. IV","Merge threshold","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Algorithm and sensitivity implemented; author value unavailable."),
      ("Sec. IV","Fig. 5b revision","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Executable reconstruction, tested tightening."),
      ("Sec. IV","Trajectory Eq. 29–31","DONE-AS-RECONSTRUCTION","stage2c/STAGE2C.md","Both printed readings, joint QP and selectable SQP."),
      ("Sec. V","NGSIM scenes with IDM/MOBIL","DONE-AS-RECONSTRUCTION","stage3/PARAMETERS.md","Source-derived initial snapshot and reconstructed scene mapping."),
      ("Sec. V","Static limits, Figs. 6–8","NOT-REPRODUCED (measured)","partD/static_caps.json","80/60 caps do not bind the registered velocity envelope."),
      ("Sec. V","Construction, Figs. 9–11","NOT-REPRODUCED (measured)","partA/DIAGNOSIS.md","Primary observed collision and standstill; geometry distinctions recorded."),
      ("Sec. V","Table I","PARTIAL","../results/aggregate/reference5.csv","Complete five-trial condition table remains pending."),
      ("Sec. V","Frenetix, A*, RS baselines","PARTIAL","partD/INVESTIGATIONS.md","Local matched baselines run; public Frenetix integration blocked."),
      ("Sec. V","Red-to-green, Table II/Fig. 13","PARTIAL","stage5/continuous_signal_witness.json","Measured prefixes; full distance and arrival campaigns pending."),
      ("Sec. V","Green-to-red, Table III/Fig. 14","PARTIAL","stage6/COMPARISON.md","Prefix comparisons and nominal channel sensitivity."),
      ("Sec. V","Lead braking, Table IV/Figs. 15–16","PARTIAL","partD/lead_binding.json","Four continuous-motion paired windows completed."),
      ("Sec. V","15 trials per cell","PARTIAL","LEDGER.md","Unexecuted; five-trial gate precedes fifteen."),
      ("Engineering","Tests","DONE","partD/pytest.txt","Full suites and city equality evidence."),
      ("Engineering","Harness and ledger","DONE-AS-RECONSTRUCTION","LEDGER.md","Checkpointed routes and explicit censoring."),
      ("Engineering","Gallery and ZIP","DONE" if archive_ready else "PARTIAL","../OUTPUT_GALLERY.html","Fresh extraction verification is recorded with the archived source hash."),
      ("Engineering","Safety checker guarantee","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Old limitation documented and optional conservative checker tested."),
      ("Engineering","Full-route campaigns","PARTIAL","partA/DIAGNOSIS.md","Observed primary route plus separate reconstruction sensitivities."),
      ("Author inputs","Unrecoverable experiment settings","BLOCKED-ON-MISSING-INFORMATION","MISSING_INFORMATION.md","Questions and substitutes recorded for corresponding authors."),
    ]
    text=f"# Final reproduction checklist\n\nGenerated at commit {commit()}. These statuses describe the evidence currently available. The full-route scales remain explicit in the ledger.\n\n"
    text+="| Section | Item | Status | Evidence and scope |\n|---|---|---|---|\n"
    for section,item,status,path,note in rows:
        # Paths to root-level result directories need two parent components.
        if path.startswith("../results/"):path="../"+path
        text+=f"| {section} | {item} | **{status}** | [{note}]({path}) |\n"
    text+="\n## Section closure counts\n\nA resolved row has status DONE, DONE-AS-RECONSTRUCTION or NOT-REPRODUCED (measured). Counts describe resolved checklist questions.\n\n| Section | Resolved / total | Closure percentage |\n|---|---:|---:|\n"
    for section in dict.fromkeys(row[0] for row in rows):
        part=[row for row in rows if row[0]==section]
        resolved=sum(row[2] in ("DONE","DONE-AS-RECONSTRUCTION","NOT-REPRODUCED (measured)") for row in part)
        text+=f"| {section} | {resolved}/{len(part)} | {100*resolved/len(part):.1f}% |\n"
    text+="\nThe corresponding author parameters and processed scenes remain unavailable. The result is an auditable research reconstruction with measured negative outcomes.\n"
    evaluation=read(DOC/"partA/variants_evaluation.json",{})
    partB=read(DOC/"partB/CHECKPOINT.json",{})
    historical=read(DOC/"partB/historical_results.json",{})
    if historical.get("rows"):
        records=[]
        for trial in historical["rows"]:
            spec=trial["spec"];metrics=trial.get("metrics",{})
            label=("computationally censored" if trial["status"]=="CENSORED"
                   else "controller/simulator failure" if not metrics or trial.get("termination") in ("worker_error","simulator_failure")
                   else "completed" if metrics.get("compliant_success") else "scientifically failed")
            records.append({"condition":spec["condition"],"method":spec["method"],"seed":spec["seed"],
                            "classification":label,"termination":trial.get("termination"),"reason":trial.get("error"),
                            "simulated_limit_s":spec["duration"],"simulated_s":trial.get("simulated_seconds"),
                            "wall_limit_s":trial.get("timeout_seconds"),"wall_s":trial.get("wall_seconds"),
                            "arrived":trial.get("arrived"),"peak_host_memory_fraction":trial.get("peak_host_memory_fraction")})
        with (DOC/"partB/runtime_triage.csv").open("w",newline="",encoding="utf-8") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    distance=read(DOC/"partD/checklist_distance_results.json",{})
    distance_complete=(len(distance.get("rows",[]))==280 and all(r["status"]=="DONE" for r in distance.get("rows",[])))
    tasks=[
      ("A1","DONE","partA/stop_forensics.json","Saved state replay with masks, terminal counts, restrictions and commands."),
      ("A2","DONE-AS-RECONSTRUCTION","partA/DIAGNOSIS.md","Late infeasibility, higher-cost alternative, execution mismatch and deadlock."),
      ("A3","DONE-AS-RECONSTRUCTION","partA/kinematics.json","Conditional settled-lane-center minima and two-area witnesses."),
      ("A4","DONE-AS-RECONSTRUCTION" if evaluation and all(r.get("metrics") for r in evaluation.get("rows",[])) else "PARTIAL",
       "partA/DIAGNOSIS.md","Registered calibration and disjoint evaluation; default retained."),
      ("B1","DONE" if partB.get("selection") else "PARTIAL","stage5/route_scaling.json","Measured completed-route throughput subject to RAM cap."),
      ("B2","DONE" if partB.get("historical_terminal_attempts")==28 else "PARTIAL","partB/runtime_triage.csv","Every requested historical slot and its computational/scientific classification."),
      ("B3","PARTIAL","partA/sparql_probe.json","Slower canonical-equivalent candidate rejected; timing defect corrected before Part B."),
      ("C1","PARTIAL","../../results/aggregate/primary5.csv","Five-trial design remains unexecuted at the Part B checkpoint."),
      ("C2","PARTIAL","LEDGER.md","Fifteen-trial scale remains gated on completed scale five."),
      ("C3","PARTIAL","../../results/aggregate/ngsim5.csv","Separate NGSIM construction table; 80 requested slots."),
      ("C4","DONE-AS-RECONSTRUCTION","../../results/aggregate/historical_reruns.json","Observed and censored counts, route-unit intervals and paired tests."),
      ("D1","DONE-AS-RECONSTRUCTION","partD/static_caps.json","Effective sets, velocity range and physical type saturation."),
      ("D2","DONE-AS-RECONSTRUCTION" if distance_complete else "PARTIAL","partD/INVESTIGATIONS.md","Registered grid and continuous-model mechanism checks."),
      ("D3","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Legacy limitation and optional conservative enclosure checker."),
      ("D4","DONE-AS-RECONSTRUCTION","partD/extensions_summary.json","Configurable delay/loss/rate with nominal sensitivity."),
      ("D5","DONE-AS-RECONSTRUCTION","partD/extensions_summary.json","Native SUMO pedestrian observations and protected geometry."),
      ("D6","DONE-AS-RECONSTRUCTION","partD/extensions_summary.json","Takeover event and fallback response are logged."),
      ("D7","PARTIAL","partD/frenetix_build_install.txt","Public code installation attempted; dependency/toolchain blockers retained."),
      ("D8","DONE-AS-RECONSTRUCTION","partD/INVESTIGATIONS.md","Fig. 5b and merge rule, unknown numerical threshold and sweep spread."),
      ("E1","DONE","MISSING_INFORMATION.md","Every missing quantity, substitute and prepared author question."),
      ("F1","DONE-AS-RECONSTRUCTION","stage6/COMPARISON.md","Published comparisons with scope and uncertainty."),
      ("F2","DONE" if archive_ready else "PARTIAL","../OUTPUT_GALLERY.html","Gallery, index and claim audit updated."),
      ("F3","DONE","CHECKLIST_FINAL.md","One status and evidence link per checklist item."),
      ("F4","DONE" if archive_ready and partB else "PARTIAL","stage7/package_verification.json","Final full suites, city equality, smoke and fresh extraction."),
    ]
    text+="\n## Task closure matrix\n\n| Item | Status | Evidence |\n|---|---|---|\n"
    for item,status,path,note in tasks:text+=f"| {item} | **{status}** | [{note}]({path}) |\n"
    (DOC/"CHECKLIST_FINAL.md").write_text(text,encoding="utf-8")
    record("checklist report","DONE","python tools/reports/checklist_report.py",str(DOC/"CHECKLIST_FINAL.md"))


if __name__=="__main__":main()
