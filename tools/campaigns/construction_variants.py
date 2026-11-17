"""Registered construction calibration and disjoint evaluation diagnostics."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.benchmark import specs,run_worker
from tools.campaigns.common import commit,hashes,save,record
from tools.campaigns.native import trial_folder
from tools.reports.aggregate import observed
from kars.research.sumo import prepare_offline

VARIANTS=[
    ("default",{}),
    ("horizon60",{"steps":60}),
    ("extra_inflation0p25",{"inflation_margin":.25}),
    ("lateral_ay1p5",{"acceleration_lower":[-4.,-1.5],"acceleration_upper":[2.,1.5]}),
    ("safe_previous_maneuver",{"fallback_behavior":"safe_previous_maneuver"}),
]


def make_spec(name,changes,split,campaign):
    rows=[s for s in specs(campaign,2,["construction_ngsim_small"],full_route=True) if s["method"]=="KARS"]
    result=deepcopy(rows[0 if split=="calibration" else 1])
    seed=11000 if split=="calibration" else 12000
    result.update(seed=seed,condition=f"{split}_{name}",variant=name,split=split)
    result["overrides"].update(changes)
    result["overrides"]["trial_initialization"]["background_seed"]=seed
    if name=="lateral_ay1p5":result["offline_cache_tag"]="ay1p5"
    return result


def outcome(row):
    if not observed(row):return None
    import pandas as pd
    frame=pd.read_csv(trial_folder(row["spec"])/"ego.csv")
    inbound=frame[frame.road_id=="in"]
    transitions=max(0,int(inbound.lane.ne(inbound.lane.shift()).sum())-1)
    m=row["metrics"]
    return {"clean":int(m["collision_events"]==0 and m["rule_violations"]==0),
            "two_lane_changes":int(transitions>=2),"transitions":transitions,
            "progress_m":float(frame.x.max()-frame.x.iloc[0]),"arrival":bool(m["arrived"]),
            "collision_events":m["collision_events"],"rule_violations":m["rule_violations"]}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--campaign",default="construction_variants")
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--timeout",type=float,default=1800)
    parser.add_argument("--retry-censored-timeout",type=float)
    args=parser.parse_args()
    out=ROOT/"docs/reproduction_20261103/partA"
    calibration=[make_spec(name,changes,"calibration",args.campaign) for name,changes in VARIANTS]
    save(out/"variants_protocol.json",{"command":sys.argv,"commit":commit(),"source_sha256":hashes(),
         "calibration":calibration,"evaluation_seed":12000,
         "selection":"lexicographic clean, >=2 inbound lane transitions, progress, tie declared variant order; all calibration outcomes must be observed",
         "unit":"one matched perturbed NGSIM initial scene per split; deterministic per seed; no scene-population inference",
         "primary":"paper-informed default; selected reconstruction reported separately",
         "workers":args.workers,"wall_limit":args.timeout})
    for spec in calibration:
        config=spec["overrides"]
        cache=ROOT/f"docs/reproduction_20261103/stage5/offline_{config['steps']}"
        cache=cache.with_name(cache.name+("_"+spec["offline_cache_tag"] if spec.get("offline_cache_tag") else "")+".json")
        if not cache.exists():prepare_offline(cache,config)
    rows=[]
    with ThreadPoolExecutor(args.workers) as pool:
        for row in pool.map(lambda s:run_worker(s,args.timeout),calibration):
            rows.append(row)
            save(out/"variants_calibration.json",{"rows":rows,"outcomes":[outcome(r) for r in rows]})
            print(row["spec"]["variant"],row["status"],outcome(row),flush=True)
    if args.retry_censored_timeout is not None:
        if args.retry_censored_timeout<=args.timeout:parser.error("retry budget must exceed the original wall budget")
        attempts=list(rows)
        for i,row in enumerate(rows):
            if row["status"]!="CENSORED":continue
            retry=deepcopy(row["spec"]);retry["campaign"]+="_wall_retry"
            rows[i]=run_worker(retry,args.retry_censored_timeout)
            attempts.append(rows[i])
        save(out/"variants_calibration.json",{"rows":rows,"all_attempts":attempts,"outcomes":[outcome(r) for r in rows]})
    if any(outcome(row) is None for row in rows):
        record("Part A/variants","BLOCKED",repr(sys.argv),str(out/"variants_calibration.json"))
        return 1
    selected=max(enumerate(rows),key=lambda pair:(outcome(pair[1])["clean"],
                 outcome(pair[1])["two_lane_changes"],outcome(pair[1])["progress_m"],-pair[0]))[1]["spec"]["variant"]
    save(out/"variants_selection.json",{"selected":selected,"commit":commit(),"calibration_only":True})
    chosen=dict(VARIANTS)[selected]
    evaluation=[make_spec("default",{},"evaluation",args.campaign)]
    if selected!="default":evaluation.append(make_spec(selected,chosen,"evaluation",args.campaign))
    with ThreadPoolExecutor(min(args.workers,len(evaluation))) as pool:
        evaluation_wall=max(args.timeout,args.retry_censored_timeout or args.timeout)
        rows=list(pool.map(lambda s:run_worker(s,evaluation_wall),evaluation))
    save(out/"variants_evaluation.json",{"selected":selected,"rows":rows,"outcomes":[outcome(r) for r in rows],
         "interpretation":"tuned reconstruction diagnostic; default stays primary; one evaluation scene"})
    record("Part A/variants","DONE" if all(observed(r) for r in rows) else "CENSORED",repr(sys.argv),str(out/"variants_evaluation.json"))
    print("evaluation",selected,[outcome(r) for r in rows],flush=True)
    return 0


if __name__=="__main__":sys.exit(main())
