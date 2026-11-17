"""Forecast/current-view checks reconstructed at the same archived RS state."""
import argparse
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from kars.research.sumo import static_knowledge,observe_knowledge,settings
from kars.research.planner import configuration_space
from kars.research.baselines import current_frame
from kars.research.dynamics import PointState
from kars.research.safety import checker_for
from tools.campaigns.common import save,commit,record


def valid(plan,rules,checker,dt):
    motion=plan.get("continuous_motion")
    if motion is None:return None
    check=checker_for(checker)
    for left,right,control in zip(motion["states"],motion["states"][1:],motion["controls"]):
        t,*vector=left
        if not check(PointState.from_vector(vector,t),control,dt,rules):return False
    return True


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("campaign")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    rows=[]
    for path in sorted((ROOT/"results/raw"/args.campaign).glob("*/RS/*/plans.json")):
        folder=path.parent
        spec=json.loads((folder/"inputs.json").read_text())["spec"]
        config=settings(spec["overrides"])
        config["lead_intent_broadcast"]=config["experiment"]["kind"]=="lead_braking"
        observations={round(z["time"],6):z for z in
                      (json.loads(line) for line in (folder/"trace.jsonl").read_text().splitlines())}
        for plan in json.loads(path.read_text()):
            now=plan["time"];observed=observations.get(round(now,6))
            if observed is None:continue
            ego=SimpleNamespace(**observed["ego"])
            vehicles=[SimpleNamespace(**v) for v in observed["vehicles"]]
            lights=[(ego.traffic_light,0,496.-ego.x,ego.traffic_light_state)] if ego.traffic_light else []
            connection=SimpleNamespace(vehicle=SimpleNamespace(getNextTLS=lambda _:lights))
            kg=static_knowledge(config)
            observe_knowledge(kg,connection,vehicles,ego,now,config,spec["scenario"])
            semantic=kg.restrictions()
            future=[configuration_space(r,ego.length,ego.width) for r in semantic]
            current=[configuration_space(r,ego.length,ego.width) for r in current_frame(semantic,now)]
            fields={}
            for checker in ("legacy","conservative"):
                a,b=valid(plan,current,checker,config["dt"]),valid(plan,future,checker,config["dt"])
                fields[checker]={"current_valid":a,"forecast_valid":b,
                                 "binding_or_not_certified":(a and not b) if a is not None and b is not None else None}
            rows.append({"condition":spec["condition"],"seed":spec["seed"],"time":now,"checks":fields,
                         "restriction_ids":{"current":[r.source for r in current],"future":[r.source for r in future]}})
    save(args.output,{"command":sys.argv,"commit":commit(),"rows":rows,
         "definition":"same RS observed state and participants, both knowledge views derived from the same semantic frame; conservative rejection includes unresolved cases"})
    record("Part D/same-state binding","DONE",repr(sys.argv),str(args.output))
    print(len(rows),{c:sum(bool(r["checks"][c]["binding_or_not_certified"]) for r in rows) for c in ("legacy","conservative")})


if __name__=="__main__":main()
