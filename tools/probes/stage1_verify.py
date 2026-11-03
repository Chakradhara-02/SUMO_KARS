'Session-reproducible Stage 1 diagnostics, never a paper-equivalence claim.\n\nRun with --source-root pointing at the frozen audit copy for before evidence.\nAll solver inputs, LP starts and solver exits are saved to the output folder.\n\n\nCommand: python tools/probes/stage1_verify.py'
import argparse,hashlib,json,sys,time
from pathlib import Path
from contextlib import contextmanager

ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser()
parser.add_argument('--source-root',type=Path,default=ROOT)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--phase',choices=['cases','compare'],default='cases')
parser.add_argument('--inputs',type=Path)
parser.add_argument('--case',action='append')
args=parser.parse_args()
sys.path.insert(0,str(args.source_root.resolve()))
import numpy as np
from shapely.geometry import box
from shapely import from_wkt
from kars.research import trajectory as tm
from kars.research import planner as pm
from kars.research.dynamics import PointState,PointMassModel,InputBounds,StateBounds
from kars.research.knowledge import Restriction
from tools.probes.profile_research import fixture
assert Path(tm.__file__).resolve().is_relative_to(args.source_root.resolve()),'Wrong source tree imported'


def serial(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,Path):return str(value)
    raise TypeError(type(value).__name__)


def save(path,value):
    path.write_text(json.dumps(value,indent=2,default=serial))


def encode_inputs(call):
    state,regions,model,weights=call[:4]
    restrictions=call[4] if len(call)>4 else []
    allowed=call[5] if len(call)>5 else None
    return {'initial':state.vector().tolist(),'time':state.time,'regions':[r.wkt for r in regions],
        'dt':model.dt,'input_lower':model.inputs.lower,'input_upper':model.inputs.upper,
        'velocity_lower':model.states.velocity_lower,'velocity_upper':model.states.velocity_upper,
        'weights':{'acceleration':weights.acceleration,'jerk':weights.jerk,'reference':weights.reference,'reading':weights.reading},
        'restrictions':[{'kind':r.kind,'region':r.region.wkt,'source':r.source,'active':r.active,
            'prohibited_velocity':r.prohibited_velocity,'protected':r.protected,'category':r.category,
            'motion':getattr(r,'motion',None),'reference_time':getattr(r,'reference_time',0.)} for r in restrictions],
        'allowed':allowed.wkt if allowed is not None else None}


@contextmanager
def capture():
    attempts=[];active=None
    original_optimize=pm.optimize_trajectory
    original_lp=tm.linprog
    originals=[]
    def lp(*a,**kw):
        started=time.perf_counter();r=original_lp(*a,**kw)
        if active is not None:active['lp'].append({'success':r.success,'status':r.status,'message':r.message,
            'initial_guess':r.x.tolist() if r.success else None,'elapsed_ms':(time.perf_counter()-started)*1000})
        return r
    def wrap_minimize(original):
        def minimize(*a,**kw):
            started=time.perf_counter();r=original(*a,**kw);elapsed=(time.perf_counter()-started)*1000
            violations=[];violated=[]
            for constraint_index,constraint in enumerate(kw.get('constraints',[])):
                if hasattr(constraint,'A'):
                    val=constraint.A@r.x
                    violations.append(max(0.,float(np.max(constraint.lb-val)),float(np.max(val-constraint.ub))))
                    for index in np.flatnonzero((constraint.lb-val>1e-7)|(val-constraint.ub>1e-7)):
                        violated.append({'constraint':constraint_index,'row':int(index),'value':float(val[index]),
                                         'lower':float(np.broadcast_to(constraint.lb,val.shape)[index]),
                                         'upper':float(np.broadcast_to(constraint.ub,val.shape)[index])})
            bounds=kw.get('bounds');bound_violation=None
            if bounds is not None:
                low,high=(bounds.lb,bounds.ub) if hasattr(bounds,'lb') else np.asarray(bounds).T
                bound_violation=max(0.,float(np.max(low-r.x)),float(np.max(r.x-high)))
            if active is not None:active['sqp'].append({'success':bool(r.success),'status':int(r.status),'message':str(r.message),
                'objective':float(r.fun),'initial_guess':np.asarray(a[1] if len(a)>1 else kw['x0']).tolist(),
                'max_linear_constraint_violation':max(violations,default=0.),'violated_linear_constraints_at_1e_7':violated,
                'max_input_bound_violation':bound_violation,'elapsed_ms':elapsed})
            return r
        return minimize
    def optimize(*a,**kw):
        nonlocal active
        active={'inputs':encode_inputs(a),'options':kw,'lp':[],'sqp':[]}
        attempts.append(active)
        result=original_optimize(*a,**kw)
        active['result']={'feasible':result.feasible,'residual':result.residual,'message':result.message,
                          'solver_diagnostics':getattr(result,'solver_diagnostics',None)}
        active=None
        return result
    pm.optimize_trajectory=optimize;tm.linprog=lp
    modules=[tm]
    try:
        from kars.research import quadratic
        modules.append(quadratic)
    except ImportError:pass
    for module in modules:
        if hasattr(module,'minimize'):
            originals.append((module,module.minimize));module.minimize=wrap_minimize(module.minimize)
    try:yield attempts
    finally:
        pm.optimize_trajectory=original_optimize;tm.linprog=original_lp
        for module,original in originals:module.minimize=original


def case_runs():
    cases=[(f'construction_{length}_{width}',30,(length,width)) for length in [6,8,10] for width in [3,4.5,6]]
    cases += [('passing_snapshot_30',30,None),('passing_snapshot_60',60,None)]
    rows=[];all_inputs=[]
    for name,steps,dimensions in cases:
        if args.case and name not in args.case:continue
        planner,state,kg,allowed,center,ego,scene=fixture(steps)
        if dimensions:
            length,width=dimensions
            kg.add_obstacle('sensitivity_construction',box(116,-6.8,116+length,-6.8+width),category='construction')
        with capture() as attempts:
            started=time.perf_counter();plan=planner.plan(state,kg,allowed,center,ego['length_m'],ego['width_m'])
        inputs={'id':name,'attempts':attempts,'accepted_controls':plan.trajectory.controls.tolist() if plan.feasible else None,
                'accepted_states':[s.vector().tolist() for s in plan.trajectory.states] if plan.feasible else None}
        all_inputs.append(inputs)
        lp=any(item['success'] for a in attempts for item in a['lp'])
        sqp_fail=any(not item['success'] for a in attempts for item in a['sqp'])
        classification=('accepted' if plan.feasible else 'c: solver/formulation defect' if lp and sqp_fail
                        else 'b: no joint dynamics witness' if not lp else 'unclassified geometry/solver failure')
        row={'id':name,'seed':1211,'steps':steps,'dimensions':dimensions,'feasible':plan.feasible,
            'reason':plan.reason,'classification':classification,'dp_chain_exists':bool(plan.search and plan.search.chain),
            'joint_history_lp_feasible':lp,'sqp_non_success_seen':sqp_fail,'attempt_count':len(attempts),
            'elapsed_ms':(time.perf_counter()-started)*1000,'objective':plan.trajectory.objective if plan.feasible else None,
            'residual':plan.trajectory.residual if plan.trajectory else None,
            'infrastructure_relaxation_would_trigger':getattr(plan,'infrastructure_relaxation_would_trigger',None),
            'timings_ms':plan.timings_ms,'solver_diagnostics':getattr(plan.trajectory,'solver_diagnostics',None) if plan.trajectory else None}
        rows.append(row);save(args.output/'cases.json',rows);save(args.output/'inputs.json',all_inputs)
        print(json.dumps({k:v for k,v in row.items() if k not in ('solver_diagnostics','timings_ms')},default=serial),flush=True)
    return rows


def compare():
    rows=[]
    for case in json.loads(args.inputs.read_text()):
        if args.case and case['id'] not in args.case:continue
        data=case['attempts'][-1]['inputs']
        state=PointState.from_vector(data['initial'],data['time'])
        model=PointMassModel(data['dt'],InputBounds(tuple(data['input_lower']),tuple(data['input_upper'])),
                             StateBounds(tuple(data['velocity_lower']),tuple(data['velocity_upper'])))
        weights=tm.TrajectoryWeights(**data['weights'])
        regions=[from_wkt(w) for w in data['regions']]
        restrictions=[Restriction(**{**r,'region':from_wkt(r['region'])}) for r in data['restrictions']]
        allowed=from_wkt(data['allowed']) if data['allowed'] else None
        for revise in (False,True):
            for solver in ('slsqp','osqp','hybrid'):
                started=time.perf_counter()
                result=tm.optimize_trajectory(state,regions,model,weights,restrictions,allowed,revise=revise,solver=solver)
                diagnostics=result.solver_diagnostics or {}
                previous=case.get('accepted_states')
                row={'id':case['id'],'seed':1211,'revision':revise,'solver':solver,'feasible':result.feasible,
                    'objective':result.objective,'residual':result.residual,'message':result.message,
                    'elapsed_ms':(time.perf_counter()-started)*1000,'diagnostics':diagnostics,
                    'identical_to_previous_states':bool(previous is not None and result.feasible and np.array_equal(previous,[s.vector() for s in result.states])),
                    'max_state_difference':float(np.max(np.abs(np.array(previous)-np.array([s.vector() for s in result.states])))) if previous is not None and result.feasible else None}
                rows.append(row);save(args.output/'comparison.json',rows)
                print(json.dumps({k:v for k,v in row.items() if k!='diagnostics'}),flush=True)
    return rows


if __name__=='__main__':
    args.output.mkdir(parents=True,exist_ok=True)
    save(args.output/'command.json',{'argv':sys.argv,'seed':1211,'source_root':str(args.source_root.resolve()),
        'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.source_root/'kars/research').glob('*.py')}})
    if args.phase=='compare':compare()
    else:case_runs()
