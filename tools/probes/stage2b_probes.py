'Stage 2b plan-only diagnostics; no TraCI connection or simulation is used.\n\nCommand: python tools/probes/stage2b_probes.py'
import argparse,hashlib,json,sys,time,itertools
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.optimize import linprog
from shapely.geometry import Point,box,LineString
from kars.research.sumo import settings,model_for,prepare_offline,static_knowledge
from kars.research.stage2 import paper_construction_areas
from kars.research.knowledge import ResearchKnowledge
from kars.research.dynamics import PointState
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights,segment_valid

EGO_SOURCE=ROOT/'outputs/stage2_20261102/final/construction_figure9/manifest.json'
EGO=next(v for v in json.loads(EGO_SOURCE.read_text())['ngsim']['included'] if v['sumo_vehicle']=='ego')
LENGTH,WIDTH=EGO['length_m'],EGO['width_m']


def caps():
    rows=[]
    for paper,speed in itertools.product((False,True),(80,60,30)):
        kg=static_knowledge({'paper_scenario':paper,'experiment':{'kind':'static_speed','cap_mps':speed/3.6}})
        row={'paper_scenario':paper,'profile_kmh':speed}
        for name,point in [('experimental',Point(70,-4.8)),('crosswalk',Point(435,-4.8))]:
            rules=[r for r in kg.restrictions() if r.prohibited_velocity and r.region.covers(point)]
            row[name]={'effective_open_lower_mps':min(r.prohibited_velocity[0] for r in rules),
                'prohibited_sets':[{'source':r.source,'lower_open':r.prohibited_velocity[0],'upper':'inf'} for r in rules]}
        rows.append(row)
    return rows


def maneuver_witness(speed,distance,ay=2.,vy=3.):
    """Independent LP for a right lane change at fixed longitudinal speed.

    Initial y=-10.5, target y=-13.5, final vy=0. Monotone rightward motion.
    Enforce physical first-obstacle inflation at the exact entry time, not
    only at a grid sample. This oracle is a constructive feasibility probe,
    not a replacement objective or a tuning rule in the research planner.
    """
    n=30;dt=.1;start=127-distance;initial_y=-10.5;width=WIDTH;length=LENGTH
    def effect(t):
        elapsed=np.clip(t-np.arange(n)*dt,0,dt)
        return elapsed*(t-np.arange(n)*dt)-.5*elapsed**2
    P=np.array([effect(k*dt) for k in range(1,n+1)])
    V=np.tril(np.ones((n,n)))*dt
    A=[P,-P,V,-V];b=[np.full(n,-10.5-initial_y),np.full(n,initial_y-(-18+width/2)),np.zeros(n),np.full(n,vy)]
    entry=distance/speed
    if entry<=n*dt:
        A.append(effect(entry).reshape(1,-1));b.append(np.array([-10.5-width/2-1e-6-initial_y]))
    equality=np.vstack([P[-1],V[-1]]);rhs=np.array([-13.5-initial_y,0.])
    result=linprog(np.zeros(n),A_ub=np.vstack(A),b_ub=np.concatenate(b),A_eq=equality,b_eq=rhs,
        bounds=[(-ay,ay)]*n,method='highs',options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
    if not result.success:return {'lp_feasible':False,'lp_status':int(result.status)}
    state=PointState(start,speed,initial_y,0);model=model_for(settings({'acceleration_lower':[-4,-ay],
        'acceleration_upper':[2,ay],'velocity_lower':[0,-vy],'velocity_upper':[22.2222222222,vy]}))
    from kars.research.knowledge import Restriction
    obstacle=Restriction('spatial',box(127,-10.5-width/2,133+length,-4.5+width/2),'inflated first obstacle')
    allowed=box(length,-18+width/2,1000,-width/2);valid=True;states=[state.vector().tolist()]
    for a in result.x:
        valid &= segment_valid(state,[0,float(a)],dt,[obstacle],allowed)
        state=model.step(state,[0,float(a)]);states.append(state.vector().tolist())
    return {'lp_feasible':True,'continuous_geometry_valid':bool(valid),'entry_time':entry,
            'controls':result.x.tolist(),'states':states}


def minimum_distance(speed,ay=2.,vy=3.):
    low,high=0.,speed*3
    if not maneuver_witness(speed,high,ay,vy)['lp_feasible']:return None
    for _ in range(24):
        mid=(low+high)/2
        if maneuver_witness(speed,mid,ay,vy)['lp_feasible']:high=mid
        else:low=mid
    return {'speed':speed,'ay_bound':ay,'vy_bound':vy,'distance_m':high,
            'witness':maneuver_witness(speed,high+1e-5,ay,vy)}


def two_obstacle_witness():
    """Analytic existence witness ONLY, never replayed/executed in SUMO.

    Controls come from lane-center displacement and fixed acceleration bounds;
    they are not a replacement planner and do not count as reproduced behavior.
    """
    from kars.research.planner import configuration_space
    from kars.research.knowledge import Restriction
    state=PointState(100,7.263384,-10.5,0);model=model_for(settings())
    obstacles=[configuration_space(Restriction('spatial',box(a['center'][0]-3,a['center'][1]-3,
        a['center'][0]+3,a['center'][1]+3),a['name'],category='construction'),LENGTH,WIDTH) for a in paper_construction_areas()]
    controls=[-4/3]*15+[4/3]*15
    first_end=100+state.vx*3
    coast=int(np.ceil((obstacles[0].region.bounds[2]-first_end)/(state.vx*.1)))+1
    controls += [0.]*coast+[2.]*15+[-2.]*15
    x=100+state.vx*.1*len(controls)
    controls += [0.]*(int(np.ceil((obstacles[1].region.bounds[2]-x)/(state.vx*.1)))+1)
    states=[state.vector().tolist()];valid=True
    for ay in controls:
        valid &= segment_valid(state,[0.,ay],.1,obstacles,box(LENGTH,-18+WIDTH/2,1000,-WIDTH/2))
        state=model.step(state,[0.,ay]);states.append(state.vector().tolist())
    return {'continuous_geometry_valid':bool(valid),'initial':[100,7.263384,-10.5,0],
            'controls_ay':controls,'states':states,'duration_seconds':len(controls)*.1,
            'scope':'independent constructive point-mass witness; not KARS output and not SUMO replay'}


def run(args):
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    baseline={'command':sys.argv,'seed':1211,'caps':caps(),'ego':EGO,'ego_source':str(EGO_SOURCE),
        'ego_source_sha256':hashlib.sha256(EGO_SOURCE.read_bytes()).hexdigest(),'source_sha256':{
        p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'kars/research').glob('*.py')}}
    (out/'initial.json').write_text(json.dumps(baseline,indent=2));print(json.dumps(baseline['caps']),flush=True)
    if args.caps_only:return
    rows=[]
    cases=[(v,d,-10.5,count,2.,3.) for v,d,count in itertools.product((3.,7.263384,12.),(10.,20.,27.,40.),(1,2))]
    cases += [(v,-23.,-13.5,count,2.,3.) for v,count in itertools.product((7.263384,12.),(1,2))]
    cases += [(7.263384,27.,-10.5,2,ay,vy) for ay,vy in itertools.product((.5,1.,2.),(1.,2.,3.))]
    for speed,distance,y,count,ay,vy in cases:
        overrides={'steps':30,'dt':.1,'grid':1.,'acceleration_lower':[-4,-ay],'acceleration_upper':[2,ay],
                   'velocity_lower':[0,-vy],'velocity_upper':[22.2222222222,vy]}
        config=settings(overrides);model=model_for(config);cache=out/f'offline_ay{ay}.json'
        if not cache.exists():prepare_offline(cache,overrides)
        planner=ResearchPlanner(cache,model,30,1.,CostWeights(*config['alpha']),TrajectoryWeights(*config['beta']),config['merge_threshold'])
        kg=ResearchKnowledge()
        for area in paper_construction_areas()[:count]:
            x,z=area['center'];kg.add_obstacle(area['name'],box(x-3,z-3,x+3,z+3),category='construction')
        state=PointState(127-distance,speed,y,0.)
        started=time.perf_counter();plan=planner.plan(state,kg,box(LENGTH,-18+WIDTH/2,1000,-WIDTH/2),LineString([(0,-9),(1000,-9)]),LENGTH,WIDTH)
        row={'speed':speed,'distance_to_inflated_first_front':distance,'initial_y':y,'obstacles':count,'ay':ay,'vy':vy,
            'terminal_viable_cells':len(plan.adjustment.graph),'dp_chain_exists':bool(plan.search and plan.search.chain),
            'trajectory_feasible':plan.feasible,'reason':plan.reason,'elapsed_seconds':time.perf_counter()-started,
            'states':[s.vector().tolist() for s in plan.trajectory.states] if plan.feasible else [],
            'lateral_min':min(s.y for s in plan.trajectory.states) if plan.feasible else None,
            'lateral_max':max(s.y for s in plan.trajectory.states) if plan.feasible else None}
        rows.append(row);(out/'plan_only.json').write_text(json.dumps(rows,indent=2));print(json.dumps({k:v for k,v in row.items() if k!='states'}),flush=True)
    minima=[minimum_distance(speed,ay,vy) for speed,ay,vy in itertools.product((3.,7.263384,12.),(.5,1.,2.),(1.,2.,3.))]
    (out/'minimum_lookahead.json').write_text(json.dumps(minima,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'outputs/stage2b_20261103/plan_before')
    p.add_argument('--caps-only',action='store_true');run(p.parse_args())
