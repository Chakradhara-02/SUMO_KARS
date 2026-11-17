"""Constrained lane-center witnesses. These are not KARS or SUMO executions."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog
from shapely.geometry import box

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from kars.research.dynamics import PointState
from kars.research.knowledge import Restriction
from kars.research.planner import configuration_space
from kars.research.sumo import settings,model_for
from kars.research.trajectory import segment_valid
from tools.campaigns.common import commit,hashes,save,record


def settled_change(n,displacement,dt=.1):
    ticks=np.arange(1,n+1)
    position=np.maximum(0,ticks[:,None]-np.arange(n)[None,:]-.5)*dt**2
    position[np.arange(n)[None,:]>=ticks[:,None]]=0
    velocity=np.tril(np.ones((n,n)))*dt
    result=linprog(np.zeros(n),A_ub=np.vstack([velocity,-velocity]),
                   b_ub=np.full(2*n,3.),A_eq=np.vstack([position[-1],velocity[-1]]),
                   b_eq=[displacement,0.],bounds=[(-2,2)]*n,method="highs")
    return result.x if result.success else None


def main():
    original=json.loads((ROOT/"results/raw/runtime_representative/construction_ngsim_small/KARS/10000/inputs.json").read_text())
    config=settings(original["spec"]["overrides"])
    ego=json.loads((ROOT/"results/raw/runtime_representative/construction_ngsim_small/KARS/10000/plans.json").read_text())[0]["ego"]
    rules=[]
    for area in config["paper_construction"]:
        x,y=area["center"];length,width=area["length"],area["width"]
        rules.append(configuration_space(Restriction("spatial",box(x-length/2,y-width/2,x+length/2,y+width/2),
                                                     area["name"],category="construction"),ego["length"],ego["width"]))
    candidates=[(n,settled_change(n,-3)) for n in range(1,31)]
    n,controls=next((n,c) for n,c in candidates if c is not None)
    rows=[];model=model_for(config)
    for speed in (3.,6.5370456,12.):
        first=rules[0].region.bounds
        state=PointState(first[0]-speed*n*.1-1e-4,speed,-10.5,0)
        start=state.x;history=[state.vector().tolist()]
        hold=max(0,int(np.ceil((first[2]+1e-4-(state.x+speed*n*.1))/(speed*.1))))
        sequence=[*controls,*([0.]*hold),*(-controls)]
        valid=True
        for ay in sequence:
            valid &= segment_valid(state,(0,float(ay)),.1,rules,box(ego["length"],-18+ego["width"]/2,1000,-ego["width"]/2))
            state=model.step(state,(0,float(ay)))
            history.append(state.vector().tolist())
        rows.append({"speed_mps":speed,"start_x":start,"settled_first_change_lookahead_m":speed*n*.1,
                     "duration_s":len(sequence)*.1,"two_changes_geometry_valid":bool(valid),
                     "states":history,"ay":list(map(float,sequence))})
    out=ROOT/"docs/reproduction_20261103/partA/kinematics.json"
    figure9=[]
    fig_rules=[]
    for area in config["paper_construction"]:
        x,y=area["center"]
        fig_rules.append(configuration_space(Restriction("spatial",box(x-3,y-3,x+3,y+3),area["name"],category="construction"),
                                            ego["length"],ego["width"]))
    second_n,second_control=next((k,settled_change(k,4.5)) for k in range(1,61) if settled_change(k,4.5) is not None)
    for speed in (3.,6.5370456,12.):
        state=PointState(fig_rules[0].region.bounds[0]-speed*n*.1-1e-4,speed,-10.5,0)
        start=state.x
        hold=max(0,int(np.ceil((fig_rules[0].region.bounds[2]+1e-4-(state.x+speed*n*.1))/(speed*.1))))
        sequence=[*controls,*([0.]*hold),*second_control]
        valid=True
        for ay in sequence:
            valid &= segment_valid(state,(0,float(ay)),.1,fig_rules,box(ego["length"],-18+ego["width"]/2,1000,-ego["width"]/2))
            state=model.step(state,(0,float(ay)))
        figure9.append({"speed_mps":speed,"start_x":start,"lookahead_m":speed*n*.1,
                        "duration_s":len(sequence)*.1,"two_changes_geometry_valid":bool(valid)})
    save(out,{"command":sys.argv,"commit":commit(),"source_sha256":hashes(),"seed":10000,
              "definition":"two settled 3 m lane-center changes; constant longitudinal speed; first completed at first inflated area entry; hold until first area exit; not a global optimum over arbitrary paths or braking",
              "minimum_grid_held_single_change_s":n*.1,
              "two_changes_minimum_time_lower_bound_s":2*np.sqrt(6),
              "maximum_constant_speed_between_areas_mps":(rules[1].region.bounds[0]-rules[0].region.bounds[2])/(n*.1),
              "both_changes_in_3s_with_settled_centers":False,"rows":rows,
              "Fig9_six_by_six_rows":figure9,"Fig9_second_settled_change_s":second_n*.1,
              "geometry_note":"Table-I small is 6x3 and permits a straight lane-2 path past both work areas in isolation; Fig9 is two 6x6 areas"})
    record("Part A/kinematic witness","DONE","python tools/probes/construction_kinematics.py",str(out))
    print([(r["speed_mps"],r["settled_first_change_lookahead_m"],r["two_changes_geometry_valid"]) for r in rows])


if __name__=="__main__":main()
