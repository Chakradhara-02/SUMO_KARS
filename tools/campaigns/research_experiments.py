"""Run from project root: python tools/campaigns/research_experiments.py --help."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from kars.research.experiments import condition_manifest,run_manifest

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path('outputs/research_experiments'))
    parser.add_argument('--manifest-only',action='store_true')
    parser.add_argument('--conditions',nargs='+')
    parser.add_argument('--duration',type=float,default=None,help='Explicit timeout override; default derives each condition budget from route traversal')
    parser.add_argument('--trials',type=int,default=15)
    args=parser.parse_args()
    if args.manifest_only:
        args.output.mkdir(parents=True,exist_ok=True)
        (args.output/'conditions.json').write_text(json.dumps(condition_manifest(args.trials),indent=2))
        print(args.output/'conditions.json')
    else:print(json.dumps(run_manifest(args.output,args.conditions,args.duration,args.trials),indent=2))
