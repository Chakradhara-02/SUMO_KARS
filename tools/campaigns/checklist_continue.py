"""Finish registered diagnostics and Part B, then stop at its checkpoint."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.common import record,save,commit,hashes,tests
from tools.reports.aggregate import observed,is_censored


def run(arguments,log):
    with log.open("w",encoding="utf-8") as stream:
        result=subprocess.run([sys.executable,*arguments],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    record("checkpoint/command","DONE" if result.returncode==0 else "FAILED",
           subprocess.list2cmdline([sys.executable,*arguments]),str(log))
    if result.returncode:raise RuntimeError(f"Command failed; see {log}")


def validate(part):
    folder=ROOT/"docs/reproduction_20261103"/part;folder.mkdir(exist_ok=True)
    if not tests(part):raise RuntimeError(f"{part} tests failed")
    campaign="checklist_city_"+part
    run(["main.py","run","--scenario","city","--algorithm","city","--duration","2","--city-vehicles","20",
         "--seed","1211","--output",f"results/raw/{campaign}/city/1211","--no-plots"],folder/"city.txt")
    import pandas as pd
    a=pd.read_csv(ROOT/"results/raw/stage7_city/before/city/1211/ego.csv")
    b=pd.read_csv(ROOT/f"results/raw/{campaign}/city/1211/ego.csv")
    columns=["timestamp","x","y","speed"]
    delta=(a[columns]-b[columns]).abs().max().to_dict()
    if len(a)!=len(b) or max(delta.values())!=0:raise RuntimeError("City trace differs")
    save(folder/"city_comparison.json",{"seed":1211,"samples":len(b),"max_absolute_delta":delta})
    save(folder/"validation.json",{"commit":commit(),"source_sha256":hashes(),"tests_passed":True,"city_equal":True})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-file",type=Path,default=ROOT/"docs/reproduction_20261103/EXECUTION_BUDGET.json")
    args=parser.parse_args()
    started=time.perf_counter()
    partA=ROOT/"docs/reproduction_20261103/partA"
    budget=json.loads(args.budget_file.read_text(encoding="utf-8-sig"))
    begun=datetime.fromisoformat(re.sub(r"(\.\d{6})\d+",r"\1",budget["started_utc"]).replace("Z","+00:00"))
    def hours_remaining():
        return max(0.,budget["wall_budget_hours"]-(datetime.now(timezone.utc)-begun).total_seconds()/3600)
    evaluation=json.loads((partA/"variants_evaluation.json").read_text())
    if not all(observed(r) for r in evaluation["rows"]):
        record("Part A/gate","CENSORED",repr(sys.argv),str(partA/"variants_evaluation.json"))
        return 1
    if not (partA/"measurement_gate.json").exists():
        record("Part A/measurement gate","BLOCKED",
               "Record exception-stage elapsed times before starting Part B",str(partA/"measurement_gate.json"))
        return 1
    validation=partA/"validation.json"
    if not validation.exists() or json.loads(validation.read_text())["source_sha256"]!=hashes():
        validate("partA")
    partD=ROOT/"docs/reproduction_20261103/partD"
    distance_protocol=json.loads((partD/"checklist_distance_protocol.json").read_text())
    from tools.campaigns.native import trial_folder
    pending=sum(not (trial_folder(spec)/"checkpoint.json").exists() for spec in distance_protocol["specs"])
    if pending*300/3600>hours_remaining():
        record("distance budget","BLOCKED",repr(sys.argv),str(partD))
        return 1
    # All distance conditions and methods are retained. This is a diagnostic
    # window campaign with no arrival interpretation.
    run(["tools/campaigns/checklist_diagnostics.py","distance","--workers","1"],partD/"distance_console.txt")
    run(["tools/reports/continuous_binding.py","checklist_distance","--output",
         str(partD/"distance_binding.json")],partD/"distance_binding.txt")
    run(["tools/reports/same_state_binding.py","checklist_distance","--output",
         str(partD/"distance_same_state.json")],partD/"distance_same_state.txt")
    validate("partD")
    partB=ROOT/"docs/reproduction_20261103/partB";partB.mkdir(exist_ok=True)
    execution_error=None
    try:
        run(["tools/campaigns/route_scaling.py",
             "results/raw/runtime_representative/construction_ngsim_small/KARS/10000/checkpoint.json"],
            partB/"scaling_console.txt")
        remaining=hours_remaining()
        run(["tools/campaigns/historical_reruns.py","--budget-hours",str(remaining)],partB/"historical_console.txt")
    except RuntimeError as error:
        execution_error=str(error)
    run(["tools/reports/aggregate.py","historical_reruns"],partB/"aggregate.txt")
    validate("partB")
    results=partB/"historical_results.json"
    runs=json.loads(results.read_text()) if results.exists() else {"rows":[],"requested":28}
    scaling=ROOT/"docs/reproduction_20261103/stage5/route_scaling.json"
    scale=json.loads(scaling.read_text()) if scaling.exists() else {}
    checkpoint={"commit":commit(),"command":sys.argv,"source_sha256":hashes(),"wall_s_this_orchestrator":time.perf_counter()-started,
                "historical_requested":runs["requested"],"historical_terminal_attempts":len(runs["rows"]),
                "observed":sum(observed(r) for r in runs["rows"]),
                "censored":sum(is_censored(r) for r in runs["rows"]),
                "simulator_errors":sum(not observed(r) and not is_censored(r) for r in runs["rows"]),
                "selection":scale.get("production_selection"),"execution_error":execution_error,
                "pending":{"static_signal_braking_scale5":340,"ngsim_construction_scale5":80,
                           "reference_scale5_total":420,"reference_scale15_total":1260},
                "stop_reason":"Requested Part B checkpoint. No scale-5/15 campaign launched.",
                "limitation":"calibration/evaluation use one mapped NGSIM snapshot per split; author settings unavailable"}
    save(partB/"CHECKPOINT.json",checkpoint)
    record("Part B/checkpoint","DONE",repr(sys.argv),str(partB/"CHECKPOINT.json"))
    print(checkpoint)
    run(["tools/reports/checklist_archive.py"],partB/"archive.txt")
    run(["tools/reports/checklist_report.py"],partB/"report.txt")
    run(["tools/reports/paper_comparison.py","historical_reruns"],partB/"comparison.txt")
    run(["tools/reports/output_gallery.py"],partB/"gallery.txt")
    run(["tools/reproduce.py","--smoke","--campaign","checklist_final_smoke"],partB/"smoke.txt")
    return 0


if __name__=="__main__":sys.exit(main())
