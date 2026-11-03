"""Exercise matched native adapters then stage tests. Command: python tools/campaigns/harness_smoke.py."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.native import base,execute
from tools.campaigns.common import save,record,tests,commit

def main():
    rows=[]
    for method in ('KARS','RS','ASTAR','FRENET'):
        c=base('construction','stage4');c.update(steps=6,dt=.2,research_method=method,knowledge_export='current')
        s=dict(campaign='stage4_smoke',stage='stage4',condition='construction',method=method,seed=10000,duration=2.,scenario='semi_dynamic',overrides=c)
        rows.append(execute(s));print(method,rows[-1]['status'],flush=True)
    save(ROOT/'docs/reproduction_20261103/stage4/smoke.json',{'commit':commit(),'command':sys.argv,'runs':rows,'scope':'software smoke, shortened horizon; not paper trials'})
    record('stage4/smoke','DONE' if all(r['status']=='DONE' for r in rows) else 'FAILED','python tools/campaigns/harness_smoke.py','docs/reproduction_20261103/stage4/smoke.json')
    tests('stage4')

if __name__=='__main__':main()
