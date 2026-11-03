'Declared planner sensitivity on NGSIM-derived initial scenes, never replay.\n\nCommand: python tools/probes/research_sensitivity.py'
import argparse,ast,csv,hashlib,itertools,json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from shapely.geometry import box
from tools.probes.profile_research import fixture
from kars.research.sumo import settings


def parameter_inventory():
    config=settings()
    def flatten(d,prefix=''):
        result={}
        for key,value in d.items():
            path=prefix+key
            if isinstance(value,dict):result.update(flatten(value,path+'.'))
            else:result[path]=value
        return result
    rows=[]
    for name,value in flatten(config).items():
        status=('SPECIFIED' if name in ['dt','steps','grid','background_model'] else 'AUTHOR_VALUE_NOT_RECOVERED')
        note={'dt':'0.1 s in reported static setup; dynamic 60 steps',
              'steps':'30 static/semi-dynamic, 60 dynamic',
              'grid':'Reported 1 m squares; centred origin is an engineering choice',
              'background_model':'IDM/MOBIL explicitly named by the paper',
              'alpha':'Eq. 27 gives symbols; no numerical alpha1/alpha2/alpha3 recovered',
              'beta':'Eq. 29/prose beta1-3; repeated beta2 is ambiguous; no numerical values recovered',
              'merge_threshold':'Threshold mentioned in IV-B; numerical value not recovered'}.get(name,
              'Current reconstruction setting; not an identified author parameter. No author calibration claimed.')
        rows.append({'parameter':name,'current_value':value,'status':status,'note':note})
    tolerances=[]
    for path in sorted((ROOT/'kars/research').glob('*.py')):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node,ast.Constant) and isinstance(node.value,float) and 0<node.value<1e-4:
                tolerances.append({'file':str(path.relative_to(ROOT)),'line':node.lineno,'value':node.value})
    return {'scope':'Every current research_config.yaml setting plus fixed reconstruction choices below; not a claim that every possible experimental parameter is known.',
        'config_parameters':rows,
        'construction_geometry':{'small':{'published_m':[6,3],'status':'SPECIFIED'},
            'medium':{'published_m':[8,4.5],'status':'SPECIFIED'},
            'large':{'published_m':[6,3],'status':'AMBIGUOUS_DUPLICATION_OF_SMALL'},
            'note':'Do not silently correct Table I. Sensitivity dimensions are hypotheses, not recovered large-area dimensions.'},
        'unrecovered_fixed_choices':{
            'f1_center':'distance of spatial centroid to road centreline',
            'f2_extent':'positive longitudinal extent ratio; no extra normalization',
            'f3_velocity_norm':'Euclidean absolute difference of axial polygon velocity centroids',
            'cost_unit_normalization':'SI values directly combined; author scaling unknown',
            'objective_typo_interpretation':'three independent beta weights; conventional third position difference',
            'lateral_tie_break':'minimise squared corridor-centre deviation while holding longitudinal controls fixed',
            'SQP_solver':'SciPy SLSQP; paper names SQP but not this software',
            'SQP_primary_options':{'maxiter':1000,'ftol':1e-13,'scale':'max(1,max(abs(H))/1000)'},
            'SQP_lateral_options':{'maxiter':500,'ftol':1e-13},
            'numerical_tolerances':'final residual 1e-7; corridor buffer 1e-8; geometry/transition and predicate epsilons in source, not author tolerances',
            'grid_alignment':'cell centres at integer multiples of grid',
            'geometry_connectivity':'topological touching, including corner contacts',
            'configuration_space':'front-bumper reference, conservative axis-aligned bounding-box inflation',
            'participant_forecast':'constant velocity occupancies with +/- half-dt active interval',
            'prediction_uncertainty':'no calibrated uncertainty margin',
            'witness_search_budget':{'labels':50000,'seconds':20},
            'background_actuator':'TraCI speed/sublane requests plus SUMO independent safety; acceleration command floor -8 m/s2',
            'map_geometry':'three reconstructed 3.2 m lanes; exact author map/layout not recovered',
            'scenario_details':'crosswalk/stop/zone/marking geometry, lead initial gap and deceleration profile, full signal schedules and construction layout not recovered',
            'source_scene_selection':'Peachtree origin 1163030300, vehicle 21, start frame 88, 31 frames; not identified author subset',
            'coordinate_transform':'straight tangent inferred from selected source window; initial SUMO lateral speed zero',
            'seeds_and_trial_initialization':'local seeds declared; author per-trial seeds/initial conditions not recovered',
            'independent_baselines':'author code revision/configuration and matched scenario adapters not recovered'},
        'small_numerical_literals_from_current_source':tolerances,
        'performance_only_cache_limits':{'geometry_bounds':8192,'boundary_edges':2048,'WKT_parse':2048,'prepared_SPARQL':32},
        'sweep_scope':'81 joint alpha/merge cases, six beta perturbations, nine hypothetical construction rectangles; other inventory settings held fixed, not calibrated',
        'exact_paper_reproduction':False}


def cases():
    # Joint alpha/merge factorial includes the declared [1,1,1], .25 baseline.
    for alpha in itertools.product([.25,1.,4.],repeat=3):
        for merge in [0.,.25,1.]:
            yield {'id':f'alpha_{alpha}_merge_{merge}','family':'alpha_merge',
                   'overrides':{'alpha':list(alpha),'merge_threshold':merge}}
    for i in range(3):
        for factor in [.25,4.]:
            beta=[.1,.3,1.];beta[i]*=factor
            yield {'id':f'beta_{i+1}_factor_{factor}','family':'beta','overrides':{'beta':beta}}
    for length,width in itertools.product([6.,8.,10.],[3.,4.5,6.]):
        yield {'id':f'hypothetical_geometry_{length}_{width}','family':'construction_geometry',
               'overrides':{},'dimensions':[length,width]}


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


def run(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True);rows=[]
    (output/'parameter_inventory.json').write_text(json.dumps(parameter_inventory(),indent=2))
    for case in cases():
        planner,state,kg,allowed,center,ego,scene=fixture(30,case['overrides'])
        if 'dimensions' in case:
            length,width=case['dimensions']
            # Fixed near edge; only length/width vary. All dimensions are
            # sensitivity hypotheses, never silently a corrected paper size.
            kg.add_obstacle('sensitivity_construction',box(116,-6.8,116+length,-6.8+width),category='construction')
        start=time.perf_counter();p=planner.plan(state,kg,allowed,center,length=ego['length_m'],width=ego['width_m'])
        trajectory=[s.vector().tolist() for s in p.trajectory.states] if p.feasible else []
        ax=p.trajectory.controls[:,0] if p.feasible else np.array([])
        rows.append({'id':case['id'],'family':case['family'],'overrides':case['overrides'],
            'dimensions':case.get('dimensions'),'feasible':p.feasible,'reason':p.reason,
            'elapsed_ms':(time.perf_counter()-start)*1000,'retained_nodes':len(p.adjustment.graph),
            'chain_hash':digest(p.search.chain) if p.search else None,'trajectory_hash':digest(trajectory),
            'objective':p.trajectory.objective if p.feasible else None,
            'terminal_vx':trajectory[-1][1] if trajectory else None,
            'mean_planned_vx':float(np.mean([s[1] for s in trajectory])) if trajectory else None,
            'longitudinal_control_rms':float(np.sqrt(np.mean(ax**2))) if len(ax) else None,
            'max_control_jerk':float(np.max(np.abs(np.diff(ax)))/.1) if len(ax)>1 else None})
        (output/'results.json').write_text(json.dumps(rows,indent=2))
        print(case['id'],p.feasible,flush=True)
    baseline=next(r for r in rows if r['overrides']=={'alpha':[1.,1.,1.],'merge_threshold':.25})
    for r in rows:
        r['same_chain_as_baseline']=r['chain_hash']==baseline['chain_hash']
        r['same_trajectory_as_baseline']=r['trajectory_hash']==baseline['trajectory_hash']
    (output/'results.json').write_text(json.dumps(rows,indent=2))
    with (output/'results.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary={'cases':len(rows),'seed':1211,'horizon_steps':30,'dt':.1,
        'baseline_id':baseline['id'],'families':{family:{'cases':sum(r['family']==family for r in rows),
        'feasible':sum(r['feasible'] for r in rows if r['family']==family),
        'distinct_chains':len({r['chain_hash'] for r in rows if r['family']==family and r['feasible']}),
        'distinct_trajectories':len({r['trajectory_hash'] for r in rows if r['family']==family and r['feasible']})}
        for family in ['alpha_merge','beta','construction_geometry']},
        'reference_mode':scene['mode'],'source_sha256':scene['source_sha256'],
        'scope':'Open-loop planned states/controls on one fixed source-derived initial scene. No replay, native closed-loop campaign, author calibration or statistical generalization.',
        'exact_paper_reproduction':False}
    (output/'summary.json').write_text(json.dumps(summary,indent=2));return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'docs/research_sensitivity')
    print(json.dumps(run(p.parse_args().output),indent=2))
