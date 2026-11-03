"""Post-fix native, equivalence and pinned tests. Command: <venv python> tools/campaigns/validate_stage6.py."""
import json,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import run,record,save,tests,commit
from tools.campaigns.native import execute

def main():
    out=ROOT/'docs/reproduction_20261103/stage6';p='docs/reproduction_20261103/stage6/'
    check=run('stage6/geometry-equivalence',[sys.executable,'tools/probes/projection_equivalence.py','--before','590fadb'],p+'projection_equivalence.txt')
    old=json.loads((ROOT/'results/raw/reference5/construction_synthetic_large_10x4p5/KARS/10000/checkpoint.json').read_text());spec=old['spec']
    spec.update(campaign='synthetic_route_repair',stage='stage6',duration=2.)
    result=execute(spec);save(out/'synthetic_route_repair.json',{'before_error':old['error'],'before_commit':old['commit'],
        'result':result,'scope':'same failed synthetic scene, shortened startup regression, not an arrival trial'})
    record('stage6/synthetic-route-repair',result['status'],'python tools/campaigns/validate_stage6.py',p+'synthetic_route_repair.json')
    clean=run('stage6/clean-reduced-command',[sys.executable,'tools/campaigns/clean_smoke.py','--campaign','fresh_venv_v2'],p+'clean_smoke_v2.txt')
    passed=tests('stage6')
    status=check==0 and result['status']=='DONE' and clean==0 and passed
    save(out/'validation.json',{'commit':commit(),'command':sys.argv,'interpreter':sys.executable,'geometry_equivalent':check==0,
        'synthetic_native_startup_fixed':result['status']=='DONE','fresh_native_reduced_passed':clean==0,'full_tests_passed':passed})
    return 0 if status else 1

if __name__=='__main__':sys.exit(main())
