"""Fixed source-derived plan fixtures. Command: imported by calibration/profile probes."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from shapely.geometry import box,LineString
from kars.research.sumo import settings,model_for,prepare_offline
from kars.research.knowledge import ResearchKnowledge
from kars.research.dynamics import PointState
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights


def fixture(stage,overrides=None,seed=9101,center=132.,dimensions=(6.,6.),steps=30):
    config=settings({'steps':steps,**(overrides or {})});model=model_for(config)
    folder=ROOT/'docs/reproduction_20261103'/stage;folder.mkdir(parents=True,exist_ok=True)
    cache=folder/f'offline_{steps}.json'
    if not cache.exists():prepare_offline(cache,config)
    manifest=json.loads((ROOT/'outputs/stage2_20261102/final/construction_figure9/manifest.json').read_text());scene=manifest['ngsim']
    ego=next(v for v in scene['included'] if v['sumo_vehicle']=='ego');kg=ResearchKnowledge();kg.begin_frame(0.)
    for v in scene['included']:
        if v['sumo_vehicle']=='ego':continue
        kg.add_vehicle(v['sumo_vehicle'],PointState(v['x_m'],v['speed_mps'],v['y_m'],0),v['length_m'],v['width_m'],steps,.1)
    if dimensions is not None:
        length,width=dimensions
        kg.add_obstacle('first',box(center-length/2,-7.5-width/2,center+length/2,-7.5+width/2),category='construction')
        kg.add_obstacle('second',box(175,-16.5,181,-10.5),category='construction')
    state=PointState(100,ego['speed_mps']*(.95 if seed%2 else 1.05),-10.5,0)
    planner=ResearchPlanner(cache,model,steps,1.,CostWeights(*config['alpha']),
        TrajectoryWeights(*config['beta'],reading=config['trajectory_objective_reading']),config['merge_threshold'],
        trajectory_solver=config['trajectory_solver'])
    return planner,state,kg,box(ego['length_m'],-18+ego['width_m']/2,1000,-ego['width_m']/2),LineString([(0,-9),(1000,-9)]),ego,scene
