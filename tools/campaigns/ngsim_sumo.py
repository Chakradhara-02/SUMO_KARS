'Run a pinned NGSIM initial-condition reconstruction, never assert exact replay.\n\nCommand: python tools/campaigns/ngsim_sumo.py'
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from kars.research.sumo import prepare_offline
from kars.simulation import run_simulation

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('window',type=Path)
    p.add_argument('--output',type=Path,default=Path('outputs/ngsim_sumo'))
    p.add_argument('--duration',type=float,default=3.)
    p.add_argument('--gui',action='store_true',help='Open native SUMO GUI for this same initial scene')
    p.add_argument('--steps',type=int,default=30);p.add_argument('--dt',type=float,default=.1)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    overrides={'ngsim_scene_dir':str(a.window.resolve()),'steps':a.steps,'dt':a.dt}
    cache=prepare_offline(a.output/'offline.json',overrides)
    result=run_simulation('static','research',seed=1211,duration=a.duration,gui=a.gui,output=a.output/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    print(json.dumps(result,indent=2))
