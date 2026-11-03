'Run graph-only semantic mutations and an independent continuous-state probe.\n\nCommand: python tools/probes/research_probes.py'
import argparse,json,math,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
import networkx as nx
from scipy.optimize import linprog
from rdflib import Literal
from shapely.geometry import Point,box,LineString
from kars.research.knowledge import ResearchKnowledge,K,GEO
from kars.research.dynamics import PointState,PointMassModel,InputBounds,StateBounds
from kars.research.reachability import OfflineReachability
from kars.research.adjustment import adjust_reachable_set
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights
from tools.probes.validate_reproduction import validate


def semantic_probes():
    rows=[]
    with tempfile.TemporaryDirectory() as folder:
        model=PointMassModel(.2);cache=Path(folder)/'offline.json';OfflineReachability.build(model,6,.25).save(cache)
        planner=ResearchPlanner(cache,model,6,.25,CostWeights(1,1,1),TrajectoryWeights(1,1,1),.25)
        def plan(kg):return planner.plan(PointState(0,4,0,0),kg,box(-5,-2,30,2),LineString([(-5,0),(30,0)]),length=0,width=0)
        def base():
            kg=ResearchKnowledge();kg.add_lane_slice('slice',box(-1,-3,30,3),6);return kg
        def record(kind,kg,mutate):
            before=plan(kg);mutate();after=plan(kg)
            signature=lambda p:sorted((r.kind,r.region.wkt,r.active,
                tuple(v if math.isfinite(v) else str(v) for v in r.prohibited_velocity) if r.prohibited_velocity else None)
                for r in p.restrictions)
            row={'mutation':kind,'before_constraints':signature(before),'after_constraints':signature(after),
                 'before_feasible':before.feasible,'after_feasible':after.feasible,
                 'before_retained_nodes':len(before.adjustment.graph),'after_retained_nodes':len(after.adjustment.graph),
                 'constraint_changed':signature(before)!=signature(after),
                 'plan_changed':before.feasible!=after.feasible or set(before.adjustment.graph)!=set(after.adjustment.graph)}
            rows.append(row)
        kg=base();kg.add_speed_zone('limit',box(-1,-3,30,3),10)
        record('speed_cap',kg,lambda:kg.static.set((K.limit,K.hasSpeedLimitValue,Literal(1.))))
        kg=base();kg.add_obstacle('obstacle',box(100,-3,110,3))
        geometry=kg.dynamic.value(K.obstacle,K.hasBoundary)
        record('obstacle',kg,lambda:kg.dynamic.set((geometry,GEO.asWKT,Literal(box(-1,-3,10,3).wkt,datatype=GEO.wktLiteral))))
        kg=base();kg.add_speed_zone('zone',box(100,-3,110,3),1)
        geometry=kg.static.value(K.zone,K.hasBoundary)
        record('geometry',kg,lambda:kg.static.set((geometry,GEO.asWKT,Literal(box(-1,-3,30,3).wkt,datatype=GEO.wktLiteral))))
        kg=base();kg.add_signal('light',box(1,-3,2,3),'G',[(0,2,'G')])
        record('signal_phase',kg,lambda:kg.dynamic.set((K.light_phase_0,K.hasCurrentColor,Literal('r'))))
    return rows


def continuous_probe():
    # A real generated, adjusted graph, not a hand-inserted spurious T edge.
    model=PointMassModel(1,InputBounds((-4,0),(2,0)),StateBounds((0,0),(10,0)))
    initial=PointState(0,4,0,0);raw=OfflineReachability.build(model,2,1).project(initial,model.states)
    road_end=8.9;adjusted=adjust_reachable_set(raw,[],box(-10,-1,road_end,1));graph=adjusted.graph
    q=model.step(initial,[2,0]);matching=[]
    for n,d in graph.nodes(data=True):
        cell=d['cell']
        if d['layer']==1 and cell.longitudinal.covers(Point(q.x,q.vx)) and cell.lateral.covers(Point(q.y,q.vy)):
            matching.append(n)
    # Independent one-step LP: x_next = 5 + 6 + .5 ax <= 8.9,
    # -4 <= ax <= 2. Feasible even under the weakest final position bound?
    check=linprog([0.],A_ub=[[.5]],b_ub=[road_end-q.x-q.vx],bounds=[(-4,2)],method='highs')
    terminals=[n for n in graph if graph.nodes[n]['layer']==2]
    ancestors=set(terminals)
    for n in terminals:ancestors.update(nx.ancestors(graph,n))
    return {'scope':'One generated two-step 4D point-mass fixture; lateral input fixed zero',
        'retained_nodes':len(graph),'retained_graph_dead_ends':len(set(graph)-ancestors),
        'root_reachable_state':q.vector().tolist(),'prefix_input':[2.,0.],
        'containing_retained_cells':matching,'root_prefix_exact':q.x==5 and q.vx==6,
        'minimum_next_x':q.x+q.vx-2,'admissible_final_x_max':road_end,
        'independent_continuation_LP_status':int(check.status),
        'counterexample_found':bool(matching and check.status==2),
        'default_resolution_counterexample':default_resolution_continuous_probe(),
        'interpretation':'Retained cells are existential sets, not certificates for every contained continuous state. Selected trajectories are still jointly checked. No pruning mathematics was changed.'}


def default_resolution_continuous_probe():
    """Same failure at paper dt/grid/horizon and declared research bounds."""
    model=PointMassModel(.1);initial=PointState(100,7.263384,0,0)
    raw=OfflineReachability.build(model,30,1).project(initial,model.states)
    boundary=108.5;adjusted=adjust_reachable_set(raw,[],box(-100,-100,boundary,100));graph=adjusted.graph
    q=initial
    for _ in range(2):q=model.step(q,[1.9,0])
    matching=[n for n,d in graph.nodes(data=True) if d['layer']==2
        and d['cell'].longitudinal.covers(Point(q.x,q.vx)) and d['cell'].lateral.covers(Point(q.y,q.vy))]
    # Independent 1D horizon LP: include vx >= 0 at EVERY future step.
    # Allow all lateral states and no intermediate cell restrictions, a weaker
    # problem. Its infeasibility therefore proves no admissible continuation.
    count=28;velocity=np.tril(np.ones((count,count)))*.1
    effect=.01*(count-np.arange(count)-.5);free=q.x+q.vx*count*.1
    A=np.vstack([velocity,-velocity]);b=np.r_[np.full(count,22.2222222222-q.vx),np.full(count,q.vx)]
    bounds=[(-4,2)]*count
    best=linprog(effect,A_ub=A,b_ub=b,bounds=bounds,method='highs')
    check=linprog(np.zeros(count),A_ub=np.vstack([A,effect]),b_ub=np.r_[b,boundary-free],bounds=bounds,method='highs')
    terminals=[n for n,d in graph.nodes(data=True) if d['layer']==30]
    backwards=set(terminals);pending=list(terminals)
    while pending:
        for parent in graph.predecessors(pending.pop()):
            if parent not in backwards:backwards.add(parent);pending.append(parent)
    return {'dt':.1,'grid_m':1,'horizon_steps':30,'remaining_steps':count,
        'scenario':'synthetic rectangular road-end constraint; source-derived initial longitudinal speed; not an author scene',
        'retained_cells':len(graph),'retained_graph_dead_ends':len(set(graph)-backwards),
        'root_reachable_state':q.vector().tolist(),'prefix_inputs':[[1.9,0],[1.9,0]],
        'containing_retained_cells':matching,
        'continuous_braking_stop_x_lower_bound':q.x+q.vx*q.vx/8,
        'minimum_discrete_terminal_x':float(free+best.fun) if best.success else None,
        'admissible_final_x_max':boundary,'independent_continuation_LP_status':int(check.status),
        'counterexample_found':bool(matching and check.status==2)}


def run(output):
    result={'superposition_and_graph':validate(),'semantic_mutations':semantic_probes(),
            'continuous_continuation':continuous_probe(),'exact_paper_reproduction':False}
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    Path(output).write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'docs/research_performance/probes.json')
    run(p.parse_args().output)
