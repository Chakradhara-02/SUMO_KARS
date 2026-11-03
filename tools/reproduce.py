"""One-command campaigns. Command: python tools/reproduce.py --smoke|--reduced|--full."""
import argparse,sys,json
from pathlib import Path
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'research_config.yaml').exists());sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit
from tools.campaigns.native import execute


def main():
    parser=argparse.ArgumentParser();m=parser.add_mutually_exclusive_group(required=True)
    m.add_argument('--smoke',action='store_true');m.add_argument('--reduced',action='store_true');m.add_argument('--full',action='store_true')
    parser.add_argument('--campaign');parser.add_argument('--workers',type=int,default=6);parser.add_argument('--timeout',type=float,default=180.)
    parser.add_argument('--conditions',nargs='+')
    parser.add_argument('--max-slots',type=int,help='Run at most this many pending slots')
    args=parser.parse_args()
    if args.smoke:
        config={'steps':6,'dt':.2,'grid':1.,'knowledge_export':'current','record_reachable_graphs':False,
                'emergency_relax_infrastructure':False,'research_method':'KARS'}
        # Short artifact components leave room for atomic filenames on Windows.
        spec={'campaign':args.campaign or 'smoke','stage':'stage7','condition':'smoke','method':'KARS',
              'seed':1211,'duration':2.,'scenario':'static','overrides':config}
        result=execute(spec)
        save(ROOT/'docs/reproduction_20261103/stage7/smoke.json',{'commit':commit(),'command':sys.argv,'result':result,
            'scope':'portable synthetic integration smoke, not an arrival/reproduction trial'})
        record('stage7/portable-smoke',result['status'],'python tools/reproduce.py --smoke','docs/reproduction_20261103/stage7/smoke.json')
        print(json.dumps({'status':result['status'],'metrics':result.get('metrics'),'error':result.get('error')},indent=2))
        return 0 if result['status']=='DONE' and result['metrics']['planner_feasible_fraction']>0 else 1
    from tools.campaigns.benchmark import main as run
    args.trials=15 if args.full else 5;args.campaign=args.campaign or ('reference15' if args.full else 'reference5_v2')
    run(args);return 0

if __name__=='__main__':sys.exit(main())
