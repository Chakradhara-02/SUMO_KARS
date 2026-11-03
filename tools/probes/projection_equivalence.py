"""Measure frozen-versus-current geometry paths. Command: python tools/probes/projection_equivalence.py --before 590fadb."""
import argparse,importlib,subprocess,sys,time,types,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit,hashes
from tools.probes.scenes import fixture
from tools.probes.profile_research import fingerprint,stages
from kars.research import planner as planner_module


def frozen(revision,stem):
    source=subprocess.check_output(['git','show',f'{revision}:kars/research/{stem}.py'],cwd=ROOT)
    name='kars.research._frozen_'+stem;module=types.ModuleType(name);sys.modules[name]=module
    exec(compile(source,revision+':'+stem+'.py','exec'),module.__dict__);return module


def geometry_hash(graph):
    digest=hashlib.sha256()
    for n,d in graph.nodes(data=True):
        digest.update(str((n,d['layer'],d['time'])).encode());digest.update(d['cell'].longitudinal.wkb);digest.update(d['cell'].lateral.wkb)
    for a,b in graph.edges:digest.update(str((a,b)).encode())
    return digest.hexdigest()


def main(before):
    old_rs=frozen(before,'reachability');old_adjust=frozen(before,'adjustment');current=planner_module.adjust_reachable_set
    out=ROOT/'docs/reproduction_20261103/stage6';rows=[]
    for n in (30,60):
        p,state,kg,allowed,center,ego,_=fixture('stage6',steps=n,dimensions=None);new_offline=p.offline
        old_offline=old_rs.OfflineReachability.load(out/f'offline_{n}.json',p.model,n,1.)
        records=[]
        for mode,offline,adjust in [('before',old_offline,old_adjust.adjust_reachable_set),('after',new_offline,current)]:
            p.offline=offline;planner_module.adjust_reachable_set=adjust
            try:
                for repeat in range(2):
                    t=time.perf_counter();cpu=time.process_time();plan=p.plan(state,kg,allowed,center,ego['length_m'],ego['width_m'])
                    records.append({'mode':mode,'repeat':repeat,'wall_seconds':time.perf_counter()-t,'cpu_seconds':time.process_time()-cpu,
                        'feasible':plan.feasible,'plan_hash':fingerprint(plan),'raw_geometry_hash':geometry_hash(plan.raw),'stages':stages(plan)})
            finally:planner_module.adjust_reachable_set=current
        exact=len({(r['plan_hash'],r['raw_geometry_hash']) for r in records})==1
        rows.append({'steps':n,'seed':9101,'exact':exact,'records':records});print(n,exact,flush=True)
    save(out/'projection_equivalence.json',{'commit':commit(),'before_commit':subprocess.check_output(['git','rev-parse',before],text=True,cwd=ROOT).strip(),
        'command':sys.argv,'source_sha256':hashes(),'scope':'matched same-process geometry/adjustment; repeated-root warm cache, no solver retuning','cases':rows})
    record('stage6/projection-equivalence','DONE' if all(r['exact'] for r in rows) else 'FAILED',
        'python tools/probes/projection_equivalence.py --before '+before,str(out/'projection_equivalence.json'))
    return 0 if all(r['exact'] for r in rows) else 1

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--before',default='590fadb');sys.exit(main(p.parse_args().before))
