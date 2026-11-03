"""Complete diagnostic signal prefixes, not arrivals. Command: python tools/campaigns/signal_windows.py."""
import copy,concurrent.futures,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.benchmark import specs,run_worker
from tools.campaigns.common import record,save,commit
from kars.research.sumo import prepare_offline

def main():
    out=ROOT/'docs/reproduction_20261103/stage5';cases=[f'{kind}_{i}' for kind,n in [('red_to_green',6),('green_to_red',4)] for i in range(1,n+1)]
    trials=[s for s in specs('signal_windows',1,cases) if s['method'] in ('KARS','RS')]
    for s in trials:s['duration']=6.;s['duration_policy']='diagnostic full 60-sample event prefix; never included in arrival denominators'
    if not (out/'offline_60.json').exists():prepare_offline(out/'offline_60.json',{'steps':60})
    save(out/'signal_window_protocol.json',{'commit':commit(),'command':sys.argv,'specs':trials,'scope':'runtime-blocker supplement, not replacement for unattempted full trials','workers':3,'timeout_seconds':240})
    record('stage5/signal-window-protocol','DONE','python tools/campaigns/signal_windows.py','docs/reproduction_20261103/stage5/signal_window_protocol.json')
    started=time.perf_counter();results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(lambda s:run_worker(s,240),trials):
            results.append(result);print(result['spec']['condition'],result['spec']['method'],result['status'],flush=True)
            save(out/'signal_window_results.json',{'commit':commit(),'command':sys.argv,'wall_seconds':time.perf_counter()-started,'runs':results})
    record('stage5/signal-windows','DONE' if all(r['status']=='DONE' for r in results) else 'FAILED','python tools/campaigns/signal_windows.py','docs/reproduction_20261103/stage5/signal_window_results.json')

if __name__=='__main__':main()
