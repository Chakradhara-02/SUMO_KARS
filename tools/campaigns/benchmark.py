"""Matched resumable trials. Command: python tools/campaigns/benchmark.py --trials 5."""
import argparse,concurrent.futures,copy,json,math,os,subprocess,sys,time
import threading
import traceback
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.native import base,trial_folder
from tools.campaigns.common import save,record,commit,hashes,tests
from kars.research.sumo import prepare_offline
from tools.campaigns.resources import MemoryRecorder

METHODS=('KARS','RS','ASTAR','FRENET')
WORKER_CAP=10
_WORKER_SLOTS=threading.BoundedSemaphore(WORKER_CAP)


def system_memory_fraction():
    if os.name!='nt':return None
    import ctypes
    class MemoryStatus(ctypes.Structure):
        _fields_=[('length',ctypes.c_uint32),('load',ctypes.c_uint32),
                  *[(name,ctypes.c_uint64) for name in ('total','available','page_total','page_available',
                                                       'virtual_total','virtual_available','extended_available')]]
    status=MemoryStatus();status.length=ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError('Cannot read Windows memory budget')
    return 1-status.available/status.total


def conditions():
    rows=[]
    for source in ('synthetic','ngsim'):
        for name,length,width in [('small',6,3),('medium',8,4.5),('large_10x4p5',10,4.5),('large_12x3',12,3)]:
            rows.append(dict(id=f'construction_{source}_{name}',kind='construction',source=source,length=length,width=width,methods=METHODS))
    for kind,delays in [('red_to_green',range(1,7)),('green_to_red',range(1,5)),('lead_braking',range(1,5))]:
        for delay in delays:rows.append(dict(id=f'{kind}_{delay}',kind=kind,delay=delay,methods=METHODS))
    for speed in (80,60,30):rows.append(dict(id=f'static_{speed}',kind='static_speed',cap_mps=speed/3.6,methods=METHODS))
    return rows


def specs(campaign,trials,selected=None,full_route=False):
    rows=[]
    p=ROOT/'outputs/stage2_20261102/final/construction_figure9/manifest.json'
    if not p.is_file():p=ROOT/'docs/reproduction_20261103/stage5/initial_scene/ego_reference.json'
    source=json.loads(p.read_text())
    ego=next(v for v in source['ngsim']['included'] if v['sumo_vehicle']=='ego')
    for condition in conditions():
        if selected and condition['id'] not in selected:continue
        c=base(condition['kind'],'stage5');c.update(paper_consistent_actuation=True,knowledge_export='current')
        if 'cap_mps' in condition:c['experiment']['cap_mps']=condition['cap_mps']
        if 'delay' in condition:c['experiment']['onset_seconds' if condition['kind']=='lead_braking' else 'switch_seconds']=condition['delay']
        if condition['kind']=='construction':
            for area in c['paper_construction']:area.update(length=condition['length'],width=condition['width'])
            c['experiment'].update(length=condition['length'],width=condition['width'])
        if condition.get('source')=='synthetic':
            c.pop('ngsim_scene_dir',None);c['synthetic_ego']={'x':100,'speed':ego['speed_mps'],'length':ego['length_m'],'width':ego['width_m'],'lane':2}
        network=ET.parse(c['network_file']).getroot()
        lanes=[network.find(f"edge[@id='{edge}']/lane") for edge in ('in','out')]
        route_length=sum(float(lane.get('length')) for lane in lanes)
        for trial in range(trials):
            # The same j perturbations are applied before any method is chosen.
            multiplier=.9+.2*((trial*7)%15)/14;jitter=-2+4*((trial*11)%15)/14
            trial_config=copy.deepcopy(c);trial_config['trial_initialization']={'ego_speed_multiplier':multiplier,'background_seed':10000+trial}
            for area in trial_config.get('paper_construction',[]):area['center']=[area['center'][0]+jitter,area['center'][1]]
            start=100+c.get('scene_translation_x',0);speed=ego['speed_mps']*multiplier
            if condition.get('source')=='synthetic':start=100
            duration=math.ceil(max(0.,route_length-start)/speed*1.5+30)
            if full_route:
                remaining=[max(0.,float(lanes[0].get('length'))-start),float(lanes[1].get('length'))]
                posted=[float(lane.get('speed')) for lane in lanes]
                duration=math.ceil(sum(length/limit for length,limit in zip(remaining,posted))+30)
            for method in condition['methods']:
                config=copy.deepcopy(trial_config);config.update(research_method=method,lead_intent_broadcast=method=='KARS' and condition['kind']=='lead_braking')
                rows.append(dict(campaign=campaign,stage='stage5',condition=condition['id'],method=method,seed=10000+trial,
                    duration=duration,scenario='semi_dynamic' if condition['kind']=='construction' else 'dynamic' if c['steps']==60 else 'static',overrides=config,
                    trial_index=trial,obstacle_jitter_m=jitter,route_length_m=route_length,initial_speed_mps=speed,
                    duration_policy='actual route remaining / perturbed initial speed * 1.5 + 30 s'))
                if full_route:
                    rows[-1].update(full_route=True,posted_road_speed_mps=posted,
                                    duration_policy='remaining distance on each routed edge / posted edge speed + 30 s')
    return rows


def _terminate_worker(process):
    if process.poll() is not None:
        return
    if os.name=='nt':
        result=subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],
            capture_output=True,timeout=5,creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode and process.poll() is None:
            raise RuntimeError('Could not terminate owned campaign worker')
    else:
        import signal
        os.killpg(process.pid,signal.SIGTERM)
    process.wait(timeout=5)


def _worker_provenance():
    """Keep failure records writable even when process creation is unavailable."""
    result={}
    for name,reader in (('commit',commit),('source_sha256',hashes)):
        try:result[name]=reader()
        except Exception as error:
            result[name]=None
            result.setdefault('provenance_errors',{})[name]=type(error).__name__+': '+str(error)
    return result


def _run_worker(spec,timeout,memory_limit,memory_wait_seconds):
    folder=trial_folder(spec);folder.mkdir(parents=True,exist_ok=True)
    checkpoint=folder/'checkpoint.json'
    if checkpoint.exists():
        row=json.loads(checkpoint.read_text())
        if row.get('source_sha256')!=hashes():raise RuntimeError('Checkpoint source drift; choose a fresh campaign ID')
        if json.dumps(row['spec'],sort_keys=True)!=json.dumps(spec,sort_keys=True):raise RuntimeError('Checkpoint specification drift; choose a fresh campaign ID')
        return row
    file=folder/'spec.json';save(file,spec);start=time.perf_counter()
    peak_memory=system_memory_fraction()
    waiting=time.perf_counter()
    while peak_memory is not None and peak_memory>memory_limit:
        elapsed=time.perf_counter()-waiting
        save(folder/'status.json',{'state':'waiting_resources','time':0.,
             'host_memory_fraction':peak_memory,'memory_limit':memory_limit,'resource_wait_seconds':elapsed})
        if elapsed>=memory_wait_seconds:
            row={'spec':spec,'status':'CENSORED','termination':'memory_limit',
                 'error':'host RAM unavailable before launch','worker_launched':False,
                 'wall_seconds':time.perf_counter()-start,'simulated_limit_seconds':spec['duration'],
                 'simulated_seconds':None,'arrived':None,'peak_host_memory_fraction':peak_memory,
                 **_worker_provenance(),'timeout_seconds':timeout,
                 'resource_policy':{'memory_limit':memory_limit,'worker_cap':WORKER_CAP,
                                    'preflight_wait_seconds':memory_wait_seconds}}
            save(folder/'status.json',{'state':'censored','time':0.,'end_reason':'memory_limit'})
            save(checkpoint,row)
            return row
        time.sleep(min(.5,max(0.,memory_wait_seconds-elapsed)))
        peak_memory=system_memory_fraction()
    resource_wait_seconds=time.perf_counter()-waiting
    start=time.perf_counter()
    with (folder/'console.txt').open('w',encoding='utf-8') as stream:
        process=subprocess.Popen([sys.executable,str(ROOT/'tools/campaigns/native.py'),'--spec',str(file)],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0,start_new_session=os.name!='nt')
        recorder=MemoryRecorder(folder,process.pid)
        termination=None
        try:
            while process.poll() is None:
                memory=system_memory_fraction()
                if memory is not None:peak_memory=max(peak_memory or 0,memory)
                recorder.sample(time.perf_counter()-start,memory)
                if memory is not None and memory>memory_limit:
                    termination='memory_limit';break
                remaining=timeout-(time.perf_counter()-start)
                if remaining<=0:
                    termination='wall_timeout';break
                try:process.wait(timeout=min(1.,remaining))
                except subprocess.TimeoutExpired:pass
        except Exception:
            _terminate_worker(process)
            raise
        if termination:
            _terminate_worker(process)
            progress = folder/'status.json'
            simulated = json.loads(progress.read_text()).get('time') if progress.exists() else None
            save(folder/'status.json',{'state':'censored','time':simulated,'end_reason':termination})
            save(checkpoint,{'spec':spec,'status':'CENSORED','error':'per-trial wall timeout' if termination=='wall_timeout' else 'host RAM exceeds declared 80% ceiling','wall_seconds':time.perf_counter()-start,
                'termination':termination,'simulated_limit_seconds':spec['duration'],'simulated_seconds':simulated,'arrived':None,
                **_worker_provenance(),'timeout_seconds':timeout})
    if not checkpoint.exists():save(checkpoint,{'spec':spec,'status':'FAILED','error':f'worker exit {process.returncode}',
        'termination':'worker_error','simulated_limit_seconds':spec['duration'],'simulated_seconds':None,'arrived':None,
        **_worker_provenance(),'wall_seconds':time.perf_counter()-start})
    row=json.loads(checkpoint.read_text())
    row['peak_host_memory_fraction']=peak_memory
    row['timeout_seconds']=timeout
    row['worker_launched']=True
    row['resource_wait_seconds']=resource_wait_seconds
    row['resource_observation']=recorder.summary()
    row['resource_policy']={'memory_limit':memory_limit,'worker_cap':WORKER_CAP,'preflight_wait_seconds':memory_wait_seconds}
    save(checkpoint,row)
    return row


def run_worker(spec,timeout,*,memory_limit=.8,memory_wait_seconds=60.):
    """Bound coordinator concurrency, wait for RAM, and preserve launch errors."""
    if not 0<memory_limit<=.8 or memory_wait_seconds<0 or timeout<=0:
        raise ValueError('Invalid worker resource allowance')
    folder=trial_folder(spec)
    if (folder/'checkpoint.json').exists():
        return _run_worker(spec,timeout,memory_limit,memory_wait_seconds)
    with _WORKER_SLOTS:
        began=time.perf_counter()
        try:
            return _run_worker(spec,timeout,memory_limit,memory_wait_seconds)
        except Exception as error:
            folder.mkdir(parents=True,exist_ok=True)
            (folder/'coordinator_error.txt').write_text(traceback.format_exc(),encoding='utf-8')
            row={'spec':spec,'status':'FAILED','termination':'worker_error',
                 'error':str(error),'error_type':type(error).__name__,
                 'wall_seconds':time.perf_counter()-began,'simulated_limit_seconds':spec['duration'],
                 'simulated_seconds':None,'arrived':None,**_worker_provenance(),
                 'timeout_seconds':timeout,'resource_policy':{'memory_limit':memory_limit,
                 'worker_cap':WORKER_CAP,'preflight_wait_seconds':memory_wait_seconds}}
            save(folder/'status.json',{'state':'failed','time':None,'end_reason':'worker_error','error':str(error)})
            save(folder/'checkpoint.json',row)
            return row


def main(args):
    if not 1<=args.workers<=WORKER_CAP:raise ValueError(f'Workers must be between1 and{WORKER_CAP}')
    out=ROOT/'docs/reproduction_20261103/stage5';rows=specs(args.campaign,args.trials,args.conditions,full_route=True)
    for steps in (30,60):
        if not (out/f'offline_{steps}.json').exists():prepare_offline(out/f'offline_{steps}.json',{'steps':steps})
    protocol={'command':sys.argv,'commit':commit(),'source_sha256':hashes(),'workers':args.workers,'timeout_seconds':args.timeout,'trials_per_cell_requested':args.trials,'specs':rows}
    save(out/(args.campaign+'_protocol.json'),protocol);record('stage5/launch','DONE',subprocess.list2cmdline(sys.argv),str(out/(args.campaign+'_protocol.json')))
    started=time.perf_counter();results=[]
    # Submit one seed per cell before extending any cell; interruption remains
    # resumable with an unambiguous attempted/completed count.
    rows.sort(key=lambda r:(r['trial_index'],r['duration'],r['condition'],r['method']))
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        limit = getattr(args, 'max_slots', None)
        pending = [s for s in rows if not (trial_folder(s)/'checkpoint.json').exists()]
        selected = pending[:limit] if limit is not None else rows
        futures={pool.submit(run_worker,s,args.timeout):s for s in selected}
        for f in concurrent.futures.as_completed(futures):
            r=f.result();results.append(r);save(out/(args.campaign+'_progress.json'),{'completed_attempts':len(results),'total_requested':len(rows),
                'elapsed_seconds':time.perf_counter()-started,'statuses':{status:sum(x['status']==status for x in results) for status in ('DONE','FAILED','BLOCKED','CENSORED')}})
            print(r['spec']['condition'],r['spec']['method'],r['spec']['seed'],r['status'],flush=True)
    checkpoints = [trial_folder(spec)/'checkpoint.json' for spec in rows]
    final_rows = [json.loads(path.read_text()) for path in checkpoints if path.exists()]
    checkpointed = len(final_rows)
    save(out/(args.campaign+'_wall.json'),{'commit':commit(),'command':sys.argv,'wall_seconds':time.perf_counter()-started,'attempted':len(results),'requested':len(rows),
         'checkpointed':checkpointed,'pending':len(rows)-checkpointed,
         'requested_trials_per_cell':args.trials,'statuses':{status:sum(x['status']==status for x in final_rows) for status in ('DONE','FAILED','BLOCKED','CENSORED')}})
    status = ('BLOCKED' if checkpointed < len(rows) else 'CENSORED'
              if all(r['status']=='CENSORED' for r in final_rows) else 'DONE'
              if all(r['status']=='DONE' for r in final_rows) else 'FAILED')
    record('stage5/campaign',status,subprocess.list2cmdline(sys.argv),str(out/(args.campaign+'_wall.json')))
    subprocess.run([sys.executable,'tools/reports/aggregate.py',args.campaign],cwd=ROOT,check=True)
    tests('stage5')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',default='reference5');p.add_argument('--trials',type=int,default=5)
    p.add_argument('--workers',type=int,default=6);p.add_argument('--timeout',type=float,default=180.)
    p.add_argument('--max-slots',type=int,help='Run at most this many pending slots')
    p.add_argument('--conditions',nargs='+');main(p.parse_args())
