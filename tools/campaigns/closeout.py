"""Stage 2c measured closeout. Command: python tools/campaigns/closeout.py."""
import concurrent.futures,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,tests,commit
from tools.campaigns.native import base
from kars.research.sumo import prepare_offline


def main():
    out=ROOT/'docs/reproduction_20261103/stage2c';specs=[]
    for mode in ('default','aligned'):
        c=base('construction','stage2c');c['paper_consistent_actuation']=mode=='aligned'
        specs.append(dict(campaign='stage2c',stage='stage2c',condition='construction',method=mode,seed=1211,duration=30.,scenario='semi_dynamic',overrides=c))
    for onset in (1,2,3,4):
        for mode in ('no_intent','intent'):
            c=base('lead_braking','stage2c');c['experiment']['onset_seconds']=onset;c['lead_intent_broadcast']=mode=='intent'
            specs.append(dict(campaign='stage2c',stage='stage2c',condition=f'lead_{onset}',method=mode,seed=1211,duration=12.,scenario='dynamic',overrides=c))
    for v in (80,60,30):
        c=base('static_speed','stage2c');c['experiment']['cap_mps']=v/3.6
        specs.append(dict(campaign='stage2c',stage='stage2c',condition=f'static_{v}',method='KARS',seed=1211,duration=20.,overrides=c))
    for steps in (30,60):
        cache=out/f'offline_{steps}.json'
        if not cache.exists():prepare_offline(cache,{'steps':steps})
    def worker(spec):
        file=out/'specs'/f"{spec['condition']}_{spec['method']}.json";save(file,spec)
        with file.with_suffix('.txt').open('w') as log:
            result=subprocess.run([sys.executable,str(ROOT/'tools/campaigns/native.py'),'--spec',str(file)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        checkpoint=ROOT/'results/raw/stage2c'/spec['condition']/spec['method']/str(spec['seed'])/'checkpoint.json'
        return json.loads(checkpoint.read_text()) if checkpoint.exists() else {'status':'FAILED','error':result.returncode,'spec':spec}
    start=time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(worker,specs))
    save(out/'run_summary.json',{'commit':commit(),'command':sys.argv,'seed':1211,'wall_seconds':time.perf_counter()-start,'runs':rows})
    record('stage2c/native','DONE' if all(r['status']=='DONE' for r in rows) else 'FAILED','python tools/campaigns/closeout.py',str(out/'run_summary.json'))
    tests('stage2c')


if __name__=='__main__':main()
