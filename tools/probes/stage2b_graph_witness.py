'Locate an independent lane-change witness in the retained research graph.\n\nCommand: python tools/probes/stage2b_graph_witness.py'
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from shapely.geometry import Point,box,LineString
from tools.probes.stage2b_probes import EGO,LENGTH,WIDTH,two_obstacle_witness
from kars.research.sumo import settings,model_for,static_knowledge
from kars.research.stage2 import paper_construction_areas
from kars.research.dynamics import PointState
from kars.research.planner import ResearchPlanner,configuration_space
from kars.research.costs import CostWeights,subcorridor_cost
from kars.research.trajectory import TrajectoryWeights,segment_valid
from kars.research.search import layer_regions


def run():
    out=ROOT/'outputs/stage2b_20261103';config=settings({'paper_scenario':True,'experiment':{'kind':'construction'},
        'network_file':str(ROOT/'outputs/stage2_20261102/final/network6/paper.net.xml'),'road_ymin':-18})
    model=model_for(config);weights=CostWeights(*config['alpha'])
    planner=ResearchPlanner(out/'plan_actual/offline_ay2.0.json',model,30,1,weights,TrajectoryWeights(*config['beta']),config['merge_threshold'])
    kg=static_knowledge(config)
    for area in paper_construction_areas():
        x,y=area['center'];kg.add_obstacle(area['name'],box(x-3,y-3,x+3,y+3),category='construction')
    original=json.loads((ROOT/'outputs/stage2_20261102/final/construction_figure9/manifest.json').read_text())
    for vehicle in original['ngsim']['included']:
        if vehicle['sumo_vehicle']=='ego':continue
        kg.add_vehicle(vehicle['sumo_vehicle'],PointState(vehicle['x_m'],vehicle['speed_mps'],vehicle['y_m'],0),
            vehicle['length_m'],vehicle['width_m'],30,.1)
    allowed=box(LENGTH,-18+WIDTH/2,1000,-WIDTH/2);center=LineString([(0,-9),(1000,-9)])
    plan=planner.plan(PointState(100,EGO['speed_mps'],-10.5,0),kg,allowed,center,LENGTH,WIDTH)
    witness=two_obstacle_witness();graph=plan.adjustment.graph;regions=layer_regions(graph)
    candidates=[]
    for step,vector in enumerate(witness['states'][:31]):
        x,vx,y,vy=vector
        candidates.append([n for n,d in graph.nodes(data=True) if d['layer']==step
            and d['cell'].longitudinal.distance(Point(x,vx))<1e-9 and d['cell'].lateral.distance(Point(y,vy))<1e-9])
    costs={graph.graph['root']:0.};parents={}
    for nodes in candidates[1:]:
        updated={}
        for n in nodes:
            choices=[(costs[p]+subcorridor_cost(graph.nodes[p]['cell'],graph.nodes[n]['cell'],regions[graph.nodes[n]['layer']],center,weights),p)
                     for p in graph.predecessors(n) if p in costs]
            if choices:updated[n],parents[n]=min(choices)
        costs=updated
    chain=[]
    if costs:
        n=min(costs,key=costs.get);chain=[n]
        while chain[-1] in parents:chain.append(parents[chain[-1]])
        chain.reverse()
    restrictions=[configuration_space(r,LENGTH,WIDTH) for r in kg.restrictions()]
    prefix_ok=all(segment_valid(PointState.from_vector(vector,k*.1),[0,ay],.1,restrictions,allowed)
                  for k,(vector,ay) in enumerate(zip(witness['states'][:30],witness['controls_ay'][:30])))
    result={'seed':1211,'ego':EGO,'retained_cells':len(graph),'selected_plan_feasible':plan.feasible,
        'selected_chain_cost':plan.search.cost if plan.search else None,
        'selected_terminal':plan.trajectory.states[-1].vector().tolist() if plan.feasible else None,
        'witness_prefix_present_in_graph':bool(costs),'witness_prefix_safe_with_background_forecast':prefix_ok,
        'witness_prefix_minimum_cell_cost':min(costs.values()) if costs else None,
        'matching_cells_per_layer':[len(n) for n in candidates],
        'scope':'independent feasible witness compared with unchanged DP objective; not a planner replacement'}
    (out/'graph_witness.json').write_text(json.dumps(result,indent=2))
    (out/'two_obstacle_witness_actual.json').write_text(json.dumps(witness,indent=2))
    print(json.dumps(result,indent=2))


if __name__=='__main__':run()
