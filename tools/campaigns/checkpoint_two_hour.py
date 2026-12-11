"""Frozen-science two-hour checkpoint: 1/2/4 workers, stall trace, history."""
import argparse,concurrent.futures,hashlib,json,os,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,hashes,commit
from tools.campaigns.native import trial_folder
from tools.campaigns.benchmark import system_memory_fraction,_terminate_worker
from tools.campaigns.resources import MemoryRecorder


def identity():
    return {'science':hashes(),'harness':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [Path(__file__),ROOT/'tools/campaigns/checkpoint_observer.py',ROOT/'tools/campaigns/resources.py',ROOT/'tools/campaigns/native.py']}}


def censor(spec,reason,start,simulated=None,**fields):
    return {'spec':spec,'status':'CENSORED','termination':reason,'error':reason,'wall_seconds':time.perf_counter()-start,
            'simulated_seconds':simulated,'arrived':None,'source_sha256':hashes(),'commit':commit(),**fields}


class Checkpoint:
    def __init__(self,output,protocol):
        self.output=Path(output);self.protocol=protocol;self.stop=None
        self.deadline=datetime.fromisoformat(protocol['deadline_utc']).timestamp()

    def gate(self):
        if self.stop:return False
        if identity()!=self.protocol['source']:raise RuntimeError('Frozen source changed')
        control=self.output/'CONTROL.json'
        if control.exists() and json.loads(control.read_text()).get('action')=='pause':self.stop='user_pause';return False
        if time.time()>=self.deadline-10:self.stop='two_hour_deadline';return False
        ram=system_memory_fraction()
        if ram is not None and ram>.85:self.stop='host_ram_above_85_percent';return False
        return True

    def worker(self,spec,limit,observe=False):
        folder=trial_folder(spec);checkpoint=folder/'checkpoint.json'
        if checkpoint.exists():
            row=json.loads(checkpoint.read_text());assert row['source_sha256']==hashes() and json.dumps(row['spec'],sort_keys=True)==json.dumps(spec,sort_keys=True);return row
        folder.mkdir(parents=True,exist_ok=True);save(folder/'spec.json',spec);start=time.perf_counter()
        if not self.gate():
            row=censor(spec,self.stop,start,worker_launched=False);save(checkpoint,row);return row
        env=dict(os.environ);env.update(PYTHONHASHSEED='0',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
        command=[sys.executable,str(ROOT/'tools/campaigns/checkpoint_observer.py'),'--spec',str(folder/'spec.json')]
        if observe:command.append('--observe')
        peak=system_memory_fraction();recorder=None;reason=None
        with (folder/'console.txt').open('w',encoding='utf-8') as out:
            process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0,start_new_session=os.name!='nt')
            recorder=MemoryRecorder(folder,process.pid)
            try:
                while process.poll() is None:
                    ram=system_memory_fraction();peak=max(peak or 0,ram or 0);recorder.sample(time.perf_counter()-start,ram)
                    if ram is not None and ram>.85:reason='memory_limit';self.stop='host_ram_above_85_percent';break
                    if time.time()>=self.deadline-5:reason='checkpoint_wall_limit';self.stop='two_hour_deadline';break
                    if time.perf_counter()-start>=limit:reason='per_trial_wall_limit';break
                    try:process.wait(timeout=min(1.,max(.01,self.deadline-time.time()-5)))
                    except subprocess.TimeoutExpired:pass
                if reason:_terminate_worker(process)
            except BaseException:
                _terminate_worker(process);raise
        if reason:
            status=folder/'status.json';progress=json.loads(status.read_text()).get('time') if status.exists() else None
            row=censor(spec,reason,start,progress,worker_launched=True);save(checkpoint,row);save(status,{'state':'censored','time':progress,'end_reason':reason})
        elif checkpoint.exists():row=json.loads(checkpoint.read_text())
        else:row={'spec':spec,'status':'FAILED','termination':'worker_error','error':'worker exit '+str(process.returncode),'wall_seconds':time.perf_counter()-start,'source_sha256':hashes(),'commit':commit()};save(checkpoint,row)
        row.update(peak_host_memory_fraction=peak,resource_observation=recorder.summary(),host_memory_limit=.85,worker_launched=True,wall_limit_seconds=limit)
        if hashes()!=self.protocol['source']['science']:raise RuntimeError('Science source changed during worker')
        save(checkpoint,row);return row

    def batch(self,name,group,workers,limit,observe=False):
        started=time.perf_counter();rows=[];todo=[]
        for spec in group:
            file=trial_folder(spec)/'checkpoint.json'
            if file.exists():rows.append(json.loads(file.read_text()))
            else:todo.append(spec)
        iterator=iter(todo);futures={}
        def progress():save(self.output/'STATE.json',{'stage':name,'state':'running','terminal':len(rows),'requested':len(group),'pending':len(group)-len(rows),'stop_reason':self.stop})
        progress()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            def submit():
                if not self.gate():return
                try:spec=next(iterator)
                except StopIteration:return
                futures[pool.submit(self.worker,spec,limit,observe)]=spec
            for _ in range(workers):submit()
            while futures:
                done,_=concurrent.futures.wait(futures,timeout=1.,return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    spec=futures.pop(future)
                    try:row=future.result()
                    except Exception as error:self.stop='unexpected_harness_error';save(self.output/'HARNESS_ERROR.json',{'error':repr(error)});raise
                    rows.append(row);save(self.output/(name+'_progress.json'),{'rows':rows,'terminal':len(rows),'pending':len(group)-len(rows),'stop_reason':self.stop});progress()
                    print(name,len(rows),'/',len(group),spec['seed'],spec['method'],row['status'],row.get('termination'),flush=True)
                    if row.get('termination') in ('worker_error','simulator_failure'):self.stop='unexpected_worker_error'
                    submit()
        observed=[r for r in rows if r.get('metrics') and r.get('termination') in ('arrived','duration_limit') and r['status']!='CENSORED']
        elapsed=time.perf_counter()-started
        result={'name':name,'workers':workers,'requested':len(group),'terminal':len(rows),'pending':len(group)-len(rows),'completed_evaluations':len(observed),'destination_arrivals':sum(bool(r.get('arrived')) for r in observed),'censored':sum(r['status']=='CENSORED' for r in rows),'elapsed_seconds':elapsed,'completed_evaluations_per_hour':len(observed)*3600/elapsed if todo else None,'rows':rows,'stop_reason':self.stop}
        save(self.output/(name+'_summary.json'),result);return result

    def checkpoint(self):
        groups=[*[(c['name'],c['specs']) for c in self.protocol['scaling']],('diagnostic',self.protocol['diagnostic']),('historical',self.protocol['historical'])];counts={}
        for name,specs in groups:
            rows=[json.loads((trial_folder(s)/'checkpoint.json').read_text()) for s in specs if (trial_folder(s)/'checkpoint.json').exists()]
            counts[name]={'requested':len(specs),'terminal':len(rows),'completed_evaluations':sum(bool(r.get('metrics')) and r.get('termination') in ('arrived','duration_limit') and r['status']!='CENSORED' for r in rows),'censored':sum(r['status']=='CENSORED' for r in rows),'worker_errors':sum(r.get('termination')=='worker_error' for r in rows),'pending':len(specs)-len(rows)}
        save(self.output/'CHECKPOINT.json',{'recorded_utc':datetime.now(timezone.utc).isoformat(),'commit':commit(),'source':self.protocol['source'],'deadline_utc':self.protocol['deadline_utc'],'stop_reason':self.stop,'counts':counts,'interpretation':'Completed evaluation is not successful driving. Censored attempts remain terminal and are not automatically retried.','resume_command':'python tools/campaigns/checkpoint_two_hour.py --output "'+str(self.output)+'" --hours 2 --resume','resume_requires_new_budget_after_expiry':True})
        save(self.output/'STATE.json',{'state':'stopped' if self.stop else 'scope_complete','stop_reason':self.stop,'counts':counts})

    def run(self):
        try:
            for cohort in self.protocol['scaling']:
                file=self.output/(cohort['name']+'_summary.json')
                if file.exists():continue
                self.batch(cohort['name'],cohort['specs'],cohort['workers'],self.protocol['scaling_wall_limit_seconds'])
                if self.stop:return
            if self.gate():self.batch('diagnostic',self.protocol['diagnostic'],1,1200.,True)
            if self.stop:return
            if self.gate():self.batch('historical',self.protocol['historical'],1,self.protocol['historical_wall_limit_seconds'])
        finally:self.checkpoint()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--hours',type=float,default=2);parser.add_argument('--resume',action='store_true');args=parser.parse_args();out=args.output
    plan=json.loads((out/'PROTOCOL.json').read_text());assert plan['source']==identity(),'Frozen source identity mismatch'
    if args.resume:
        assert args.hours>0
        index=len(list(out.glob('BUDGET_RESUME_*.json')))+1
        save(out/('BUDGET_RESUME_'+str(index)+'.json'),{'previous_deadline':plan['deadline_utc'],'hours':args.hours,'authorization_required':'Caller must explicitly authorize fresh runtime'})
        plan['deadline_utc']=datetime.fromtimestamp(time.time()+args.hours*3600,timezone.utc).isoformat()
        save(out/('PROTOCOL_RESUME_'+str(index)+'.json'),plan)
    with (out/'execution.lock').open('a+b') as lock:
        lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        Checkpoint(out,plan).run()


if __name__=='__main__':main()
