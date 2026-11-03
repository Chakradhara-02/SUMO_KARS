'Repeat the first timed-out KARS scene at the unchanged deadline after repair.\n\nCommand: python tools/campaigns/runtime_recheck.py'
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.benchmark import run_worker
from tools.campaigns.common import save,record,commit

def main():
    root=ROOT/'results/raw/reference5'
    paths=sorted(root.rglob('checkpoint.json'));old=next(r for r in (json.loads(p.read_text()) for p in paths)
        if r['spec']['method']=='KARS' and r.get('error')=='per-trial wall timeout')
    spec={**old['spec'],'campaign':'runtime_recheck','stage':'stage6'}
    out=ROOT/'docs/reproduction_20261103/stage6';save(out/'runtime_recheck_protocol.json',{'commit':commit(),'command':sys.argv,
        'selection':'first lexicographic timed-out KARS scene; exact frozen inputs, same wall deadline, one worker','spec':spec,'timeout':old['timeout_seconds']})
    record('stage6/runtime-recheck-protocol','DONE','python tools/campaigns/runtime_recheck.py',str(out/'runtime_recheck_protocol.json'))
    r=run_worker(spec,old['timeout_seconds']);folder=ROOT/'results/raw/runtime_recheck'/spec['condition']/'KARS'/str(spec['seed'])
    state=json.loads((folder/'status.json').read_text()) if (folder/'status.json').exists() else None
    save(out/'runtime_recheck.json',{'before':old,'after':r,'last_progress':state})
    record('stage6/runtime-recheck',r['status'],'python tools/campaigns/runtime_recheck.py',str(out/'runtime_recheck.json'))

if __name__=='__main__':main()
