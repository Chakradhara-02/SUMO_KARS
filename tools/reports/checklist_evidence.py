"""Summarize static caps, parameter sweeps and optional integration evidence."""
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import hashlib

from shapely.geometry import Point

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from kars.research.dynamics import PointState
from kars.research.sumo import static_knowledge,model_for,settings
from kars.research.reachability import OfflineReachability
from tools.campaigns.common import commit,hashes,save,record


def main():
    out=ROOT/"docs/reproduction_20261103/partD"
    out.mkdir(exist_ok=True)
    rows=[]
    for cap in (80,60,30):
        config=settings({"paper_scenario":True,"experiment":{"kind":"static_speed","cap_mps":cap/3.6}})
        model=model_for(config)
        kg=static_knowledge(config)
        rules=kg.restrictions()
        start=PointState(380,6.5370456,-4.8,0)
        offline=OfflineReachability.load(ROOT/"docs/reproduction_20261103/stage5/offline_30.json",model,30,1)
        graph=offline.project(start,model.states)
        terminal=[d["cell"] for _,d in graph.nodes(data=True) if d["layer"]==30]
        velocity=(min(c.velocity_intervals[0][0] for c in terminal),max(c.velocity_intervals[0][1] for c in terminal))
        locations={}
        for label,point in (("experimental_zone",Point(70,-4.8)),("crosswalk",Point(435,-4.8))):
            matching=[r for r in rules if r.prohibited_velocity and r.region.covers(point)]
            lower=min(r.prohibited_velocity[0] for r in matching)
            locations[label]={"effective_prohibited_lower_open_mps":lower,"intersects_reachable_velocity":velocity[1]>lower,
                              "sets":[{"source":r.source,"velocity":[r.prohibited_velocity[0],"inf"],
                                       "geometry":r.region.wkt} for r in matching]}
        physical=ROOT/f"results/raw/gallery_next/static_{cap}/KARS/10000/traffic.rou.xml"
        tree=ET.parse(physical)
        ego=tree.find("vehicle[@id='ego']")
        kind=tree.find(f"vType[@id='{ego.get('type')}']")
        checkpoint=json.loads((physical.parent/"checkpoint.json").read_text())
        rows.append({"cap_kmh":cap,"initial_state":start.vector().tolist(),"horizon_s":3.,
                     "terminal_reachable_longitudinal_speed_mps":velocity,"locations":locations,
                     "physical_ego_type":{"maxSpeed":float(kind.get("maxSpeed")),"accel":float(kind.get("accel")),
                                          "decel":float(kind.get("decel")),"source_commit":checkpoint["commit"],
                                          "source_sha256":hashlib.sha256(physical.read_bytes()).hexdigest()}})
    save(out/"static_caps.json",{"command":sys.argv,"commit":commit(),"seed":10000,"source_sha256":hashes(),"rows":rows,
                                "scope":"velocity-envelope intersection is necessary for binding; actual space-time intersection also required"})
    previous=json.loads((ROOT/"docs/reproduction_20261103/stage3/results.json").read_text())
    calibration=[r for candidate in previous["calibration"] for r in candidate["results"]]
    summary={"source_commit":previous["commit"],"source_command":previous["command"],
             "calibration_seeds":sorted({r["seed"] for r in calibration}),
             "n_calibration_plans":len(calibration),"feasible":sum(r["feasible"] for r in calibration)}
    for name,get in (("ax_rms",lambda r:r.get("ax_rms")),("terminal_x",lambda r:r["terminal"][0] if r.get("terminal") else None)):
        values=[get(r) for r in calibration if get(r) is not None]
        summary[name+"_range"]=[min(values),max(values)] if values else None
    configs=[r["config"] for r in calibration]
    for name in ("alpha","beta","merge_threshold","trajectory_objective_reading"):
        summary[name+"_values"]=sorted({json.dumps(c[name]) for c in configs})
    save(out/"prior_sweep_summary.json",summary)
    record("Part D/static and parameter evidence","DONE","python tools/reports/checklist_evidence.py",str(out/"static_caps.json"))
    print(rows)


if __name__=="__main__":main()
