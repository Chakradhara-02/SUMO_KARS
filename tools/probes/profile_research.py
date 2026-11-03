'Fixed initial-scene profiling; no trajectory replay or solver/math changes.\n\nCommand: python tools/probes/profile_research.py'
import argparse,cProfile,hashlib,io,json,pstats,sys,time,statistics,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from shapely.geometry import box,LineString
from kars.research.sumo import settings,model_for,prepare_offline,static_knowledge
from kars.research.dynamics import PointState
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights


def fixture(steps,overrides=None):
    config=settings({'steps':steps,**(overrides or {})});model=model_for(config)
    cache=ROOT/f'research_cache/profile_{steps}.json'
    if not cache.exists():prepare_offline(cache,{'steps':steps})
    manifest=json.loads((ROOT/'docs/research_evidence/ngsim_initial_conditions/manifest.json').read_text())
    scene=manifest['ngsim'];ego=next(v for v in scene['included'] if v['sumo_vehicle']=='ego')
    state=PointState(ego['x_m'],ego['speed_mps'],ego['y_m'],0.,.2)
    kg=static_knowledge(config);kg.begin_frame(state.time)
    for vehicle in scene['included']:
        if vehicle['sumo_vehicle']=='ego':continue
        q=PointState(vehicle['x_m'],vehicle['speed_mps'],vehicle['y_m'],0.,state.time)
        kg.add_vehicle(vehicle['sumo_vehicle'],q,vehicle['length_m'],vehicle['width_m'],steps,config['dt'])
    planner=ResearchPlanner(cache,model,steps,config['grid'],CostWeights(*config['alpha']),
        TrajectoryWeights(*config['beta'],reading=config.get('trajectory_objective_reading','three_weights')),config['merge_threshold'],
        corridor_revision=config.get('corridor_revision',True),continuous_viability=config.get('continuous_viability',False),
        trajectory_solver=config.get('trajectory_solver','hybrid'),continuous_viability_mode=config.get('continuous_viability_mode','bounds'))
    allowed=box(ego['length_m'],-9.6+ego['width_m']/2,1000,-ego['width_m']/2)
    return planner,state,kg,allowed,LineString([(0,-4.8),(1000,-4.8)]),ego,scene


def solve(steps,overrides=None):
    planner,state,kg,allowed,center,ego,scene=fixture(steps,overrides)
    started=time.perf_counter()
    result=planner.plan(state,kg,allowed,center,length=ego['length_m'],width=ego['width_m'])
    return result,(time.perf_counter()-started)*1000,scene


def canonical(plan):
    """Exact comparison includes all graphs/DP values, geometry and controls."""
    graph=lambda g:{'nodes':sorted(g.nodes),'edges':sorted(g.edges)}
    return normalize_payload({'raw':graph(plan.raw),'adjusted':graph(plan.adjustment.graph),
        'rejected':sorted((n,r) for n,r in plan.adjustment.rejected.items()),
        'constraints':[(r.kind,r.region.wkb_hex,r.source,r.prohibited_velocity,r.active) for r in plan.restrictions],
        'corridor':[a.geometry.wkb_hex for a in plan.corridor.areas] if plan.corridor else None,
        'chain':plan.search.chain if plan.search else None,
        'dp_values':sorted(plan.search.values.items()) if plan.search else None,
        'states':[s.vector().tolist() for s in plan.trajectory.states] if plan.feasible else None,
        'controls':plan.trajectory.controls.tolist() if plan.feasible else None,
        'objective':plan.trajectory.objective if plan.feasible else None,'reason':plan.reason})


def normalize_payload(payload):
    # SPARQL SELECT has no ORDER BY: row order is not part of the constraint
    # set's meaning. Preserve every geometry/value and every plan float exactly.
    result=dict(payload)
    result['constraints']=sorted(payload['constraints'],key=lambda r:json.dumps(r,sort_keys=True))
    return result


def payload_fingerprint(payload):
    return hashlib.sha256(json.dumps(normalize_payload(payload),sort_keys=True,separators=(',',':')).encode()).hexdigest()


def fingerprint(plan):
    return payload_fingerprint(canonical(plan))


def stages(plan):
    t=plan.timings_ms
    return {'graph_generation_ms':t.get('projection',0),'adjustment_ms':t.get('adjustment',0),
        'corridor_search_ms':t.get('areas',0)+t.get('corridors',0),
        'DP_ms':t.get('dp',0)+t.get('witness_dp',0),
        'smoothing_ms':t.get('sqp',0)+t.get('witness_sqp',0),
        'SPARQL_and_configuration_space_ms':t.get('knowledge',0),'merging_ms':t.get('merging',0)+t.get('witness_merging',0)}


def run(output,label,repeats=3,horizons=(30,60)):
    output=Path(output);output.mkdir(parents=True,exist_ok=True);rows=[]
    for steps in horizons:
        # cProfile wraps the solve only: offline load/scene preparation excluded.
        planner,state,kg,allowed,center,ego,scene=fixture(steps)
        profiler=cProfile.Profile();profiler.enable()
        plan=planner.plan(state,kg,allowed,center,length=ego['length_m'],width=ego['width_m'])
        profiler.disable();profiler.dump_stats(str(output/f'{label}_{steps}.prof'))
        stream=io.StringIO();pstats.Stats(profiler,stream=stream).strip_dirs().sort_stats('cumulative').print_stats(35)
        (output/f'{label}_{steps}_cprofile.txt').write_text(stream.getvalue().rstrip()+'\n')
        signature=fingerprint(plan);runs=[]
        for _ in range(repeats):
            current,total,_=solve(steps)
            if fingerprint(current)!=signature:
                working=ROOT/'outputs/research_performance';working.mkdir(parents=True,exist_ok=True)
                for name,result in [('profiled',plan),('unprofiled',current)]:
                    (working/f'mismatch_{label}_{steps}_{name}.json').write_text(json.dumps(canonical(result),sort_keys=True))
                raise AssertionError('Nondeterministic plan within fixed snapshot; exact payloads saved for diagnosis')
            runs.append({'total_ms':total,**stages(current)})
        row={'steps':steps,'dt':.1,'seed':1211,'feasible':plan.feasible,'fingerprint':signature,
             'raw_nodes':len(plan.raw),'raw_edges':plan.raw.number_of_edges(),
             'retained_nodes':len(plan.adjustment.graph),'runs':runs,
             'median_ms':{k:statistics.median(r[k] for r in runs) for k in runs[0]},
             'profiled_stage_ms':stages(plan),'source_sha256':scene['source_sha256'],
             'profiled_SPARQL_query_ms':sum(v[3]*1000 for k,v in pstats.Stats(profiler).stats.items()
                 if k[0].endswith('knowledge.py') and k[2]=='query'),
             'profiled_Graph_query_construction_ms':sum(v[3]*1000 for k,v in pstats.Stats(profiler).stats.items()
                 if k[0].replace('\\','/').endswith('/rdflib/graph.py') and k[2]=='query'),
             'reference_mode':scene['mode'],'selection':scene['selection']}
        # Large exact canonical graphs are reproducible working artifacts;
        # commit compact fingerprints, profiles and comparison results instead.
        working=ROOT/'outputs/research_performance';working.mkdir(parents=True,exist_ok=True)
        (working/f'{label}_{steps}_plan.json').write_text(json.dumps(canonical(plan),sort_keys=True))
        rows.append(row);print(json.dumps(row),flush=True)
    result={'label':label,'scope':'fixed NGSIM-derived initial scene snapshot from IDM/MOBIL run; no replay',
        'offline_preparation_excluded':True,'rows':rows,
        'canonical_format':'v2: unordered constraint rows sorted; all other values, graphs, DP and floating-point trajectories exact',
        'thread_environment':{k:os.environ.get(k) for k in ['PYTHONHASHSEED','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS']},
        'source_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'kars/research').glob('*.py'))}}
    (output/f'{label}.json').write_text(json.dumps(result,indent=2));return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'docs/research_performance')
    p.add_argument('--label',required=True);p.add_argument('--repeats',type=int,default=3)
    p.add_argument('--horizons',type=int,nargs='+',default=[30,60]);a=p.parse_args()
    if a.repeats<1:p.error('At least one repeat required')
    run(a.output,a.label,a.repeats,a.horizons)
