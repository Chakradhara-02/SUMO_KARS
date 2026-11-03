"""Measure local terminal-layer RS projections. Command: python tools/probes/static_area.py."""
import json,sys
from pathlib import Path
from types import SimpleNamespace
import pandas as pd
from shapely.geometry import box
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.sumo import settings,model_for,static_knowledge,prepare_offline
from kars.research.dynamics import RoadFrame
from kars.research.reachability import OfflineReachability
from kars.research.adjustment import adjust_reachable_set
from kars.research.planner import configuration_space
from tools.campaigns.common import save,record,commit

def main():
    out=ROOT/'docs/reproduction_20261103/stage6';rows=[];frame=RoadFrame();cache=out/'offline_30.json'
    if not cache.exists():prepare_offline(cache,{'steps':30})
    for speed in (80,60,30):
        folder=ROOT/f'results/raw/stage2c/static_{speed}/KARS/1211';manifest=json.loads((folder/'manifest.json').read_text());c=settings(manifest['research_config']);model=model_for(c)
        actors=pd.read_csv(folder/'traffic.csv');start=actors.timestamp.min();actors=actors[actors.timestamp==start];kg=static_knowledge(c);kg.begin_frame(float(start))
        for v in actors.itertuples():
            state=frame.observe(v,float(start));is_ego=v.vehicle_id=='ego'
            kg.add_vehicle(v.vehicle_id,state,v.length,v.width,0 if is_ego else 30,.1,ego=is_ego)
            if is_ego:ego,root=v,state
        rules=[configuration_space(r,ego.length,ego.width) for r in kg.restrictions()]
        raw=OfflineReachability.load(cache,model,30,1.).project(root,model.states)
        a=adjust_reachable_set(raw,rules,box(ego.length,-9.6+ego.width/2,1000,-ego.width/2))
        cells=[d['cell'].position for _,d in a.graph.nodes(data=True) if d['layer']==30]
        rows.append({'cap_kmh':speed,'seed':1211,'terminal_cells':len(cells),'terminal_area_m2':unary_union(cells).area,'initial_state':root.vector().tolist()})
    save(out/'static_area.json',{'commit':commit(),'command':sys.argv,'scope':'terminal-layer union, not a digitization of Fig.7','rows':rows})
    record('stage6/figure7-probe','DONE','python tools/probes/static_area.py',str(out/'static_area.json'))

if __name__=='__main__':main()
