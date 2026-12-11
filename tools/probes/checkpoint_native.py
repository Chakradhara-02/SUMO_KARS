"""Run the unchanged native scenario with streaming read-only observers."""
from pathlib import Path
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns import native
from tools.probes.checkpoint_observe import install


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--spec',type=Path,required=True);args=parser.parse_args()
    spec=json.loads(args.spec.read_text());folder=native.trial_folder(spec);folder.mkdir(parents=True,exist_ok=True)
    observations=install(folder)
    original=native.run_simulation
    def controlled(*args,**kwargs):
        kwargs['control_file']=folder/'checkpoint_control.json'
        return original(*args,**kwargs)
    native.run_simulation=controlled
    row=native.execute(spec);row['observer_summary']=observations();native.save(folder/'checkpoint.json',row)
    print(json.dumps(row,default=str),flush=True)


if __name__=='__main__':main()
