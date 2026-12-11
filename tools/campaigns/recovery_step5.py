"""Resumable recovery Step5; preserve historical outputs and use fresh IDs."""
import argparse
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from copy import deepcopy
from datetime import datetime,timezone
import hashlib,json,math,os,statistics,time,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))

from tools.campaigns.benchmark import run_worker,specs,system_memory_fraction
from tools.campaigns.native import trial_folder
from tools.campaigns.common import ROOT,save,hashes,commit
from tools.reports.aggregate import observed,is_censored


def source_identity():
    files=[ROOT/'tools/campaigns'/name for name in ('recovery_step5.py','benchmark.py','native.py','resources.py')]
    return {'research':hashes(),'coordinator':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}


def pending(specifications):
    return [spec for spec in specifications if not (trial_folder(spec)/'checkpoint.json').exists()]


def terminal_rows(specifications):
    rows=[]
    for spec in specifications:
        file=trial_folder(spec)/'checkpoint.json'
        if file.exists():
            row=json.loads(file.read_text(encoding='utf-8'))
            if json.dumps(row['spec'],sort_keys=True)!=json.dumps(spec,sort_keys=True) or row.get('source_sha256')!=hashes():
                raise RuntimeError('Checkpoint identity drift; preserve this attempt and use a fresh campaign')
            rows.append(row)
    return rows


def selection(batches):
    eligible=[b for b in batches if b['completed_evaluations']]
    if not eligible:return None
    best=max(eligible,key=lambda b:(b['completed_evaluations_per_hour'],-b['workers']))
    return {'workers':best['workers'],'timeout_seconds':max(120.,3*best['median_observed_wall_seconds']),
            'basis':'Measured terminal evaluation throughput; not destination-arrival throughput',
            'cohort':best['campaign']}


def build_plan(tag):
    if not tag or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in tag):
        raise ValueError('Invalid fresh campaign tag')
    reference=ROOT/'results/raw/runtime_representative/construction_ngsim_small/KARS/10000/checkpoint.json'
    old=json.loads(reference.read_text());limit=max(120.,3*old['wall_seconds'])
    scaling=[]
    for workers in (1,2,4,8,10):
        campaign=tag+'_w'+str(workers)
        group=[s for s in specs(campaign,workers,['construction_ngsim_small'],full_route=True) if s['method']=='KARS']
        scaling.append({'workers':workers,'campaign':campaign,'specs':group,'timeout_seconds':limit})
    archived=json.loads((ROOT/'docs/reproduction_20261103/stage5/reference5_checkpoints.json').read_text())
    archived += [json.loads(p.read_text()) for p in sorted((ROOT/'results/raw/reduced_next').rglob('checkpoint.json'))]
    cases={r['spec']['condition'] for r in archived};fresh={(s['condition'],s['method'],s['seed']):s for s in specs(tag+'_history',5,cases,full_route=True)}
    historical=[]
    for row in archived:
        s=row['spec'];new=deepcopy(fresh[s['condition'],s['method'],s['seed']]);new.update(condition=s['condition']+'_from_'+s['campaign'],historical_spec=s,historical_status=row['status'],historical_error=row.get('error'));historical.append(new)
    previous=json.loads((ROOT/'docs/reproduction_20261103/partD/checklist_distance_protocol.json').read_text())
    distance=[]
    for s in previous['specs']:
        new=deepcopy(s);new['campaign']=tag+'_distance';distance.append(new)
    construction=deepcopy(scaling[0]['specs'][0]);construction.update(campaign=tag+'_construction',condition='construction_figure9_6x6')
    from kars.research.stage2 import paper_construction_areas
    construction['overrides']['paper_construction']=paper_construction_areas()
    construction['overrides']['experiment'].update(length=6.,width=6.)
    assert len(historical)==28 and len(distance)==280
    return {'tag':tag,'head':commit(),'source':source_identity(),'scaling':scaling,'historical':historical,'distance':distance,'construction':[construction],
            'reference_checkpoint':str(reference.relative_to(ROOT)),'scaling_timeout_rule':'max(120,3*saved measured representative wall)',
            'historical_limit_rule':'max(120,3*median observed wall of throughput-selected cohort)',
            'distance_timeout_seconds':300.,'memory_limit':.8,'worker_cap':10,'preflight_wait_seconds':60.,
            'maximum_new_output_bytes':10*1024**3,'minimum_free_disk_bytes':2*1024**3,
            'scope':'NGSIM-derived initial scenes with IDM/MOBIL; no replay; no weights, bounds, safety checks or existing outcomes changed',
            'historical_unit':'One fresh audit reattempt per archived slot; duplicates are not independent scientific trials',
            'distance_unit':'280 six-second paired diagnostic windows; no destination-arrival interpretation',
            'construction_scope':'Final Fig9 two6x6 areas; scaling uses the registered TableI small6x3 condition, labeled separately',
            'campaign_gate':'PartB attempt checkpoint before distance; no420/1260 reference campaign is launched'}


class Recovery:
    def __init__(self,output,plan,hours):
        self.output=Path(output);self.plan=plan;self.output.mkdir(parents=True,exist_ok=True)
        if hours<=0:raise ValueError('Positive budget required')
        self.deadline=time.monotonic()+hours*3600
        save(self.output/'active_budget.json',{'started_utc':datetime.now(timezone.utc).isoformat(),'wall_hours':hours,'resume_tranche':True,'source':plan['source']})
        self.reason=None

    def remaining(self):return self.deadline-time.monotonic()

    def event(self,event_name,**values):
        with (self.output/'events.jsonl').open('a',encoding='utf-8') as f:
            f.write(json.dumps({'utc':datetime.now(timezone.utc).isoformat(),'event':event_name,**values})+'\n')

    def gate(self,limit):
        if self.reason:return False
        if source_identity()!=self.plan['source']:raise RuntimeError('Source changed during execution')
        control=self.output/'CONTROL.json'
        if control.exists() and json.loads(control.read_text()).get('action') in ('pause','stop'):
            self.reason='user_pause_before_launch';return False
        if self.remaining()<limit+65:self.reason='wall_budget_before_launch';return False
        import shutil
        if shutil.disk_usage(ROOT).free<self.plan['minimum_free_disk_bytes']:self.reason='disk_reserve';return False
        used=sum(file.stat().st_size for folder in (ROOT/'results/raw').glob(self.plan['tag']+'*') for file in folder.rglob('*') if file.is_file())
        if used>self.plan['maximum_new_output_bytes']:self.reason='output_budget';return False
        return True

    def batch(self,name,group,workers,limit):
        done=terminal_rows(group);todo=pending(group);start=time.perf_counter();self.event('batch_start',name=name,workers=workers,pending=len(todo),limit=limit)
        save(self.output/'STATE.json',{'stage':name,'state':'running','requested':len(group),'terminal':len(done),'pending':len(todo),'workers':workers,'timeout_seconds':limit})
        iterator=iter(todo);futures={}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            def submit_one():
                if not self.gate(limit):return False
                try:spec=next(iterator)
                except StopIteration:return False
                futures[pool.submit(run_worker,spec,limit,memory_limit=.8,memory_wait_seconds=60.)]=spec
                return True
            for _ in range(workers):
                if not submit_one():break
            while futures:
                completed,_=wait(futures,return_when=FIRST_COMPLETED,timeout=1.)
                for future in completed:
                    spec=futures.pop(future);row=future.result();done.append(row)
                    self.event('trial_terminal',batch=name,condition=spec['condition'],method=spec['method'],seed=spec['seed'],status=row['status'],termination=row.get('termination'))
                    save(self.output/(name+'_progress.json'),{'requested':len(group),'terminal':len(done),'pending':len(group)-len(done),'rows':done,'stop_reason':self.reason})
                    print(name,len(done),'/',len(group),spec['condition'],spec['method'],row['status'],row.get('termination'),flush=True)
                    if row.get('termination') in ('worker_error','simulator_failure'):
                        self.reason='unexpected_worker_error'
                    if row.get('worker_launched') is False and row.get('termination')=='memory_limit':
                        # Pause new launches instead of generating a cascade of
                        # unstarted RAM censors. Running owned jobs keep their guard.
                        self.reason='ram_unavailable_before_launch'
                    if not self.reason:submit_one()
        rows=terminal_rows(group);result={'requested':len(group),'terminal':len(rows),'pending':len(group)-len(rows),'rows':rows,'elapsed_seconds_this_batch':time.perf_counter()-start,'stop_reason':self.reason}
        save(self.output/(name+'_progress.json'),result)
        save(self.output/'STATE.json',{'stage':name,'state':'paused' if self.reason else 'batch_complete','requested':len(group),'terminal':len(rows),'pending':len(group)-len(rows),'stop_reason':self.reason})
        return result

    def run(self):
        batches=[]
        for cohort in self.plan['scaling']:
            name='scaling_w'+str(cohort['workers']);file=self.output/(name+'_summary.json')
            if file.exists():batches.append(json.loads(file.read_text()));continue
            # Preserve interrupted cohort outputs. A continuation must use the
            # original uninterrupted cohort timer or a labeled fresh cohort.
            active=deepcopy(cohort);attempt=1
            while any(trial_folder(spec).exists() for spec in active['specs']):
                folders=[trial_folder(spec) for spec in active['specs']]
                if any(folder.exists() and not (folder/'checkpoint.json').exists() for folder in folders):
                    self.reason='unfinished_scaling_worker_requires_inspection';break
                self.event('preserve_interrupted_scaling_cohort',campaign=active['campaign'])
                attempt+=1;active=deepcopy(cohort);active['campaign']=cohort['campaign']+'_attempt'+str(attempt)
                for spec in active['specs']:spec['campaign']=active['campaign']
            if self.reason:break
            save(self.output/(name+'_active_protocol.json'),active)
            data=self.batch(name,active['specs'],cohort['workers'],cohort['timeout_seconds'])
            if data['pending']:break
            valid=[r for r in data['rows'] if observed(r) and r.get('termination') in ('arrived','duration_limit')]
            summary={'workers':cohort['workers'],'campaign':active['campaign'],'elapsed_seconds':data['elapsed_seconds_this_batch'],
                     'completed_evaluations':len(valid),'destination_arrivals':sum(bool(r.get('arrived')) for r in valid),
                     'completed_evaluations_per_hour':len(valid)*3600/data['elapsed_seconds_this_batch'],
                     'median_observed_wall_seconds':statistics.median(r['wall_seconds'] for r in valid) if valid else None,'rows':data['rows']}
            save(file,summary);batches.append(summary)
            if self.reason:break
        chosen=selection(batches) if len(batches)==5 else None
        save(self.output/'scaling.json',{'batches':batches,'production_selection':chosen,'planned_worker_counts':[1,2,4,8,10]})
        if self.reason or len(batches)<5 or not chosen:
            self.checkpoint('partB',False,reason=self.reason or 'no_observed_scaling_selection');return
        save(self.output/'selection.json',chosen)
        for steps in (30,60):
            group=[s for s in self.plan['historical'] if s['overrides']['steps']==steps]
            if group:self.batch('historical_'+str(steps),group,chosen['workers'] if steps==30 else 1,chosen['timeout_seconds'])
            if self.reason:break
        history=terminal_rows(self.plan['historical']);complete=len(history)==28
        self.checkpoint('partB',complete,historical_terminal=len(history),historical_requested=28,observed=sum(observed(r) for r in history),censored=sum(is_censored(r) for r in history),reason=self.reason)
        if not complete or self.reason:return
        self.batch('distance',self.plan['distance'],1,self.plan['distance_timeout_seconds'])
        if self.reason:return
        self.batch('construction',self.plan['construction'],1,chosen['timeout_seconds'])
        self.checkpoint('step5',not self.reason and not pending(self.plan['construction']),reason=self.reason)

    def checkpoint(self,name,complete,**fields):
        save(self.output/(name.upper()+'_CHECKPOINT.json'),{'stage':name,'attempts_complete':complete,'source':self.plan['source'],'head':commit(),
             'remaining':{'scaling_cohorts':5-len(list(self.output.glob('scaling_w*_summary.json'))),'historical':len(pending(self.plan['historical'])),'distance':len(pending(self.plan['distance'])),'construction':len(pending(self.plan['construction']))},
             'interpretation':'Attempt completion is not scientific success or exact reproduction',**fields})


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--tag',required=True);parser.add_argument('--hours',type=float,default=8);parser.add_argument('--prepare-only',action='store_true');args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True);file=args.output/'PROTOCOL.json'
    if file.exists():
        plan=json.loads(file.read_text());assert plan['tag']==args.tag and plan['source']==source_identity(),'Source or campaign identity changed'
    else:
        plan=build_plan(args.tag);save(file,plan);plan=json.loads(file.read_text())
    if args.prepare_only:print('Prepared25 scaling slots,28 historical slots,280 distance slots,1 final construction');return
    # OS-held lock is released on process exit; never kill a recovered PID.
    with (args.output/'execution.lock').open('a+b') as lock:
        lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        recovery=Recovery(args.output,plan,args.hours)
        try:recovery.run()
        except Exception as error:
            recovery.checkpoint('execution',False,error_type=type(error).__name__,error=str(error));raise


if __name__=='__main__':main()
