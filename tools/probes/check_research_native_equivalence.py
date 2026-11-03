'Run fixed source-derived initial scenes in a specified Git checkout.\n\nCommand: python tools/probes/check_research_native_equivalence.py'
import argparse,json,sys
from pathlib import Path


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--project',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--scene',type=Path,required=True)
    p.add_argument('--seeds',type=int,nargs='+',default=[1211,2026]);a=p.parse_args()
    sys.path.insert(0,str(a.project.resolve()))
    from kars.research.sumo import prepare_offline
    from kars.simulation import run_simulation
    a.output.mkdir(parents=True,exist_ok=True)
    overrides={'dt':.2,'steps':6,'grid':.25,'ngsim_scene_dir':str(a.scene.resolve())}
    cache=prepare_offline(a.output/'offline.json',overrides);summaries=[]
    for seed in a.seeds:
        output=a.output/str(seed)
        metrics=run_simulation('static','research',seed=seed,duration=1.2,output=output,make_plots=False,
            config_overrides={'research_cache':str(cache),'research_overrides':overrides})
        plans=json.loads((output/'plans.json').read_text())
        summary={'seed':seed,'metrics':metrics,
            'plans':[{'time':r['time'],'trajectory':r['trajectory'],'reason':r['research']['reason']} for r in plans]}
        summaries.append(summary)
    (a.output/'comparison_plans.json').write_text(json.dumps(summaries,sort_keys=True,indent=2))
    print(a.output/'comparison_plans.json')
