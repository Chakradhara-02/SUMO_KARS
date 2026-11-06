"""Replay archived construction states without connecting to SUMO."""
import json
import sys
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from shapely import from_wkt
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from kars.research.adjustment import adjust_reachable_set
from kars.research.dynamics import RoadFrame
from kars.research.knowledge import Restriction
from kars.research.reachability import OfflineReachability
from kars.research.sumo import model_for, settings
from tools.campaigns.common import commit, hashes, save, record


def restrictions(plan):
    return [Restriction(r["kind"], from_wkt(r["shape"]), r["source"],
                        tuple(map(float,r["prohibited_velocity"])) if r["prohibited_velocity"] else None,
                        r["active"],r["protected"],r["category"],r["motion"],r["reference_time"],r["acceleration"])
            for r in plan["constraints"]]


def main():
    folder = ROOT/"results/raw/runtime_representative/construction_ngsim_small/KARS/10000"
    data = pd.read_csv(folder/"ego.csv")
    plans = json.loads((folder/"plans.json").read_text())
    config = settings(json.loads((folder/"inputs.json").read_text())["spec"]["overrides"])
    model = model_for(config)
    offline = OfflineReachability.load(ROOT/"docs/reproduction_20261103/stage5/offline_30.json",model,30,1)
    vehicle = plans[0]["ego"]
    allowed = box(vehicle["length"],-18+vehicle["width"]/2,1000,-vehicle["width"]/2)
    rows=[]
    for plan in plans:
        if plan["time"] < 4 or plan["time"] > 6.2 and plan["time"] not in (10.1,30.1,85.1):
            continue
        sample = data.iloc[np.argmin(abs(data.timestamp-plan["time"]))]
        state = RoadFrame().observe(SimpleNamespace(**sample.to_dict()),float(sample.timestamp))
        rules = restrictions(plan)
        start = time.perf_counter()
        raw = offline.project(state,model.states)
        adjusted = adjust_reachable_set(raw,rules,allowed)
        root = raw.graph["root"]
        root_reasons = adjusted.rejected.get(root,[])
        first_empty=next((k for k,mask in enumerate(adjusted.forward) if not mask.any()),None)
        last_sources=Counter()
        if first_empty is not None and first_empty>0:
            arriving=adjusted.transitions[first_empty-1]@adjusted.forward[first_empty-1]
            for node,reached in zip(adjusted.layers[first_empty],arriving):
                if reached:last_sources.update(adjusted.rejected.get(node,[]))
        ablations=[]
        for source in root_reasons:
            reduced = [r for r in rules if r.source != source]
            a = adjust_reachable_set(raw,reduced,allowed)
            ablations.append({"removed_source":source,"failure":a.failure,"retained":len(a.graph)})
        rows.append({
            "time":state.time,"state":state.vector().tolist(),"speed":sample.speed,
            "command_speed":sample.command_speed,"command_offset":sample.command_lateral_offset,
            "raw_nodes":len(raw),"retained_nodes":len(adjusted.graph),
            "terminal_viable_nodes":sum(d["layer"]==30 for _,d in adjusted.graph.nodes(data=True)),
            "forward_counts":[int(mask.sum()) for mask in adjusted.forward],
            "root_reasons":root_reasons,"root_source_ablations":ablations,
            "first_empty_forward_layer":first_empty,"last_forward_cell_rejections":dict(last_sources),
            "restriction_rejection_counts":dict(Counter(s for values in adjusted.rejected.values() for s in values)),
            "restrictions":plan["constraints"],"feasible":bool(sample.planner_feasible),
            "elapsed_s":time.perf_counter()-start,
            "actuation":[a for a in json.loads((folder/"actuation.json").read_text()) if abs(a["time"]-state.time)<1e-8],
        })
    out=ROOT/"docs/reproduction_20261103/partA/stop_forensics.json"
    save(out,{"command":sys.argv,"commit":commit(),"source_sha256":hashes(),"seed":10000,
              "dimensions":vehicle,"config":config,"rows":rows})
    record("Part A/stop replay","DONE","python tools/probes/construction_stop.py",str(out))
    print([(r["time"],r["raw_nodes"],r["retained_nodes"],r["root_reasons"]) for r in rows])


if __name__=="__main__":
    main()
