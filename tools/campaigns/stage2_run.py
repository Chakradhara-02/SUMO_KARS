'Headless, checkpointed qualitative Stage 2 runs on one pinned initial scene.\n\nExplicit event windows are not arrival trials. Full trial campaigns and\nindependent method comparisons remain Stage 5.\n\n\nCommand: python tools/campaigns/stage2_run.py'
import argparse,hashlib,json,os,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.stage2 import stage2_conditions,prepare_stage2_network,paper_construction_areas
from kars.research.sumo import prepare_offline,settings
from kars.simulation import run_simulation


def source_hashes():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [*sorted((ROOT/'kars/research').glob('*.py')),ROOT/'research_config.yaml']}


def run(args):
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    conditions=stage2_conditions();known={c['id'] for c in conditions}
    if set(args.conditions or [])-known:raise ValueError('Unknown condition')
    frozen=source_hashes()
    manifest={'command':sys.argv,'purpose':'qualitative event windows, not arrival/pass-rate trials',
        'source_sha256':frozen,'conditions':conditions,'scene':str(args.scene.resolve()),
        'threads':{k:os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','PYTHONHASHSEED')},
        'defaults':settings(),'exact_paper_reproduction':False}
    original=out/'conditions.json'
    if original.exists() and json.loads(original.read_text())['source_sha256']!=frozen:
        raise ValueError('Source changed; use a separate output directory rather than mix evidence')
    original.write_text(json.dumps(manifest,indent=2))
    network6=prepare_stage2_network(out/'network6',6,3.)
    rows=[];started=time.perf_counter()
    for c in conditions:
        if args.conditions and c['id'] not in args.conditions:continue
        if source_hashes()!=frozen:raise RuntimeError('Implementation changed during the run')
        folder=out/c['id'];checkpoint=folder/'stage2_checkpoint.json'
        if checkpoint.exists():
            rows.append(json.loads(checkpoint.read_text()));print(c['id'],'resumed from completed checkpoint',flush=True);continue
        folder.mkdir(exist_ok=True)
        kind=c['experiment']['kind'];six=kind=='construction'
        translation=0. if six else 340. if kind in ('red_to_green','green_to_red','lead_braking') else 280.
        overrides={'steps':c['steps'],'dt':.1,'grid':1.,'ngsim_scene_dir':str(args.scene.resolve()),
            'paper_scenario':True,'experiment':c['experiment'],'emergency_relax_infrastructure':False,
            'record_reachable_graphs':False,'scene_translation_x':translation,'rule_speed_tolerance':1e-6,
            'network_file':str(network6 if six else ROOT/'sumo/network/road.net.xml'),
            'road_lanes':6 if six else 3,'lane_width':3. if six else 3.2,
            'road_ymin':-18. if six else -9.6,'road_ymax':0.,'road_center_y':-9. if six else -4.8}
        if six:overrides.update(ego_target_lane=2,paper_construction=paper_construction_areas(100.,-9.))
        if c.get('pedestrian_standin'):overrides['pedestrian_standin']=c['pedestrian_standin']
        duration=args.duration if args.duration is not None else c['duration']
        cache=out/f"offline_{c['steps']}.json"
        if not cache.exists():prepare_offline(cache,{'steps':c['steps']})
        (folder/'stage2_inputs.json').write_text(json.dumps({'seed':c['seed'],'duration':duration,'overrides':overrides},indent=2))
        begin=time.perf_counter()
        print('START',c['id'],'duration',duration,'steps',c['steps'],flush=True)
        try:
            metrics=run_simulation('semi_dynamic' if six else 'dynamic' if c['steps']==60 else 'static',
                'research',seed=c['seed'],duration=duration,output=folder,make_plots=False,
                config_overrides={'research_cache':str(cache),'research_overrides':overrides})
            row={'id':c['id'],'seed':c['seed'],'duration_seconds':duration,'status':'MEASURED',
                'wall_seconds':time.perf_counter()-begin,'metrics':metrics}
        except Exception as error:
            (folder/'error.txt').write_text(traceback.format_exc())
            row={'id':c['id'],'seed':c['seed'],'duration_seconds':duration,'status':'FAILED',
                'wall_seconds':time.perf_counter()-begin,'error':str(error)}
        checkpoint.write_text(json.dumps(row,indent=2));rows.append(row)
        (out/'results.json').write_text(json.dumps(rows,indent=2))
        print('END',json.dumps(row),flush=True)
    (out/'wall_clock.json').write_text(json.dumps({'this_invocation_wall_seconds':time.perf_counter()-started,
        'sum_condition_wall_seconds':sum(r['wall_seconds'] for r in rows),'completed_conditions':len(rows)},indent=2))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'outputs/stage2_20261102/runs')
    p.add_argument('--scene',type=Path,default=ROOT/'outputs/stage2_20261102/ngsim/selected_window')
    p.add_argument('--conditions',nargs='+');p.add_argument('--duration',type=float)
    run(p.parse_args())
