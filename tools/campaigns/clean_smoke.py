"""Reduced native experiment in a fresh environment. Command: python tools/campaigns/clean_smoke.py."""
import argparse,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.native import base,execute
from tools.campaigns.common import save,record,commit

def main():
    p=argparse.ArgumentParser();p.add_argument('--campaign',default='fresh_venv');args=p.parse_args()
    c=base('static_speed','stage6');c['experiment']['cap_mps']=80/3.6;c.update(steps=6,dt=.2,knowledge_export='current')
    spec=dict(campaign=args.campaign,stage='stage6',condition='reduced_native',method='KARS',seed=1211,duration=2.,overrides=c)
    result=execute(spec);save(ROOT/'docs/reproduction_20261103/stage6/clean_smoke.json',{'commit':commit(),'command':sys.argv,'python':sys.executable,'result':result})
    record('stage6/clean-reduced',result['status'],sys.executable+' tools/campaigns/clean_smoke.py --campaign '+args.campaign,'docs/reproduction_20261103/stage6/clean_smoke.json')
    print(json.dumps(result,default=str));return 0 if result['status']=='DONE' else 1

if __name__=='__main__':sys.exit(main())
