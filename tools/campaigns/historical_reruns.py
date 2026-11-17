"""Rerun every historical slot under the measured worker/timeout selection."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.benchmark import specs,run_worker
from tools.campaigns.common import commit,hashes,save,record
from tools.campaigns.native import trial_folder
from tools.reports.aggregate import observed,is_censored


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--scaling",type=Path,default=ROOT/"docs/reproduction_20261103/stage5/route_scaling.json")
    parser.add_argument("--campaign",default="historical_reruns")
    parser.add_argument("--budget-hours",type=float,default=48.)
    args=parser.parse_args()
    selection=json.loads(args.scaling.read_text())["production_selection"]
    if not selection:parser.error("scaling has no observed terminal outcomes")
    original=json.loads((ROOT/"docs/reproduction_20261103/stage5/reference5_checkpoints.json").read_text())
    original += [json.loads(p.read_text()) for p in sorted((ROOT/"results/raw/reduced_next").rglob("checkpoint.json"))]
    cases={row["spec"]["condition"] for row in original}
    current={(s["condition"],s["method"],s["seed"]):s for s in specs(args.campaign,5,cases,full_route=True)}
    rows=[]
    for old in original:
        s=old["spec"];key=s["condition"],s["method"],s["seed"]
        row=deepcopy(current[key])
        row.update(condition=s["condition"]+"_from_"+s["campaign"],historical_spec=s,
                   historical_status=old["status"],historical_error=old.get("error"))
        rows.append(row)
    workers=selection["workers"];limit=selection["wall_s"]
    groups={30:[r for r in rows if r["overrides"]["steps"]==30],
            60:[r for r in rows if r["overrides"]["steps"]==60]}
    worker_policy={30:workers,60:1}
    from math import ceil
    pending = {steps: sum(not (trial_folder(spec)/"checkpoint.json").exists() for spec in group)
               for steps, group in groups.items()}
    batch_hours=sum(ceil(pending[steps]/worker_policy[steps])*limit/3600 for steps in groups)
    out=ROOT/"docs/reproduction_20261103/partB";out.mkdir(exist_ok=True)
    save(out/"historical_protocol.json",{"command":sys.argv,"commit":commit(),"source_sha256":hashes(),"rows":rows,
        "workers":worker_policy,"wall_limit_s":limit,"max_batch_wall_hours_remaining":batch_hours,
        "pending_at_start":pending,"max_worker_hours_remaining":sum(pending.values())*limit/3600,
        "ram_ceiling_fraction":.8,"storage_budget_gb":5,
        "unit":"one rerun per archived slot, same scene/seed/method; repeated historical units are audit attempts and are not pooled as independent trials"})
    record("Part B/rerun preregistration","DONE",repr(sys.argv),str(out/"historical_protocol.json"))
    if batch_hours>args.budget_hours:
        save(out/"historical_results.json",{"rows":[],"requested":len(rows),"wall_s":0,
             "n_observed":0,"n_censored":0,"blocked":"declared worst-case batch allowance exceeds remaining wall budget"})
        record("Part B/reruns","BLOCKED",repr(sys.argv),str(out/"historical_results.json"))
        return
    started=time.perf_counter();done=[]
    for steps,group in groups.items():
        with ThreadPoolExecutor(worker_policy[steps]) as pool:
            for row in pool.map(lambda s:run_worker(s,limit),group):
                done.append(row)
                save(out/"historical_results.json",{"rows":done,"requested":len(rows),"wall_s":time.perf_counter()-started,
                     "n_observed":sum(observed(r) for r in done),"n_censored":sum(is_censored(r) for r in done)})
                print(row["spec"]["condition"],row["spec"]["method"],row["status"],flush=True)
    record("Part B/reruns","DONE" if all(observed(r) for r in done) else "CENSORED" if any(is_censored(r) for r in done)
           else "FAILED",repr(sys.argv),str(out/"historical_results.json"))


if __name__=="__main__":main()
