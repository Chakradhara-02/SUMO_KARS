'Fixed Stage 2b comparisons. No parameter fitting, replay, or safety overrides.\n\nCommand: python tools/campaigns/stage2b_run.py'
import argparse,concurrent.futures,hashlib,json,os,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.sumo import prepare_offline
from kars.research.stage2 import prepare_stage2_network,paper_construction_areas
from kars.simulation import run_simulation


def sources():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [*sorted((ROOT/'kars/research').glob('*.py')),ROOT/'research_config.yaml',ROOT/'knowledge_graph/ontology/research.ttl']}


def conditions():
    rows=[{'id':f'static_{v}','kind':'static_speed','duration':20.,'steps':30,'cap_mps':v/3.6} for v in (80,60,30)]
    rows += [{'id':'construction','kind':'construction','duration':30.,'steps':30}]
    rows += [{'id':f'lead_{delay}_{mode}','kind':'lead_braking','duration':12.,'steps':60,
              'onset_seconds':delay,'broadcast':mode=='intent'} for delay in (1,2,3,4) for mode in ('no_intent','intent')]
    return rows


def execute(args,condition):
    folder=args.output/condition['id'];folder.mkdir(parents=True,exist_ok=True)
    frozen=sources();checkpoint=folder/'checkpoint.json'
    if checkpoint.exists():
        saved=json.loads(checkpoint.read_text())
        if saved['source_sha256']!=frozen:raise ValueError('Source changed; choose a new output root')
        return saved
    kind=condition['kind'];six=kind=='construction'
    overrides={'steps':condition['steps'],'dt':.1,'grid':1.,'ngsim_scene_dir':str(args.scene.resolve()),
        'paper_scenario':True,'experiment':{'kind':kind,'paper_scenario':True,**{k:condition[k] for k in ('cap_mps','onset_seconds') if k in condition}},
        'emergency_relax_infrastructure':False,'record_reachable_graphs':False,'record_actuation':True,
        'scene_translation_x':0. if six else 280. if kind=='static_speed' else 340.,'rule_speed_tolerance':1e-6,
        'network_file':str(args.output/'network6/paper.net.xml' if six else ROOT/'sumo/network/road.net.xml'),
        'road_lanes':6 if six else 3,'lane_width':3. if six else 3.2,
        'road_ymin':-18. if six else -9.6,'road_ymax':0.,'road_center_y':-9. if six else -4.8,
        'lead_intent_broadcast':condition.get('broadcast',False)}
    if six:
        overrides.update(ego_target_lane=2,paper_construction=paper_construction_areas())
        overrides['experiment'].update(length=6.,width=6.)
    duration=args.duration if args.duration is not None else condition['duration']
    data={'condition':condition,'seed':1211,'duration':duration,'overrides':overrides,
          'source_sha256':frozen,'command':sys.argv,'scope':'single-seed event-window diagnostic, not arrival trial'}
    (folder/'inputs.json').write_text(json.dumps(data,indent=2));started=time.perf_counter()
    try:
        metrics=run_simulation('semi_dynamic' if six else 'dynamic' if condition['steps']==60 else 'static',
            'research',seed=1211,duration=duration,output=folder,make_plots=False,
            config_overrides={'research_cache':str(args.output/f"offline_{condition['steps']}.json"),'research_overrides':overrides})
        if sources()!=frozen:raise RuntimeError('Source changed during run; do not mix evidence')
        result={**data,'status':'MEASURED','metrics':metrics,'wall_seconds':time.perf_counter()-started}
    except Exception as error:
        (folder/'error.txt').write_text(traceback.format_exc())
        result={**data,'status':'FAILED','error':str(error),'wall_seconds':time.perf_counter()-started}
    checkpoint.write_text(json.dumps(result,indent=2));return result


def main(args):
    args.output=args.output.resolve();args.output.mkdir(parents=True,exist_ok=True)
    selected=[c for c in conditions() if not args.conditions or c['id'] in args.conditions]
    if len(selected)!=len(args.conditions or selected):raise ValueError('Unknown or duplicated condition')
    for steps in sorted({c['steps'] for c in selected}):
        cache=args.output/f'offline_{steps}.json'
        if not cache.exists():prepare_offline(cache,{'steps':steps})
    if not (args.output/'network6/paper.net.xml').exists():
        prepare_stage2_network(args.output/'network6',6,3.)
    if args.single:
        result=execute(args,selected[0]);print(json.dumps(result),flush=True);return
    dispatch={'command':sys.argv,'conditions':selected,'workers':args.workers,'source_sha256':sources(),
              'policy':'preserve all outcomes; no replacement or success selection'}
    (args.output/'dispatch.json').write_text(json.dumps(dispatch,indent=2));started=time.perf_counter();rows=[]
    def worker(condition):
        cmd=[sys.executable,str(Path(__file__).resolve()),'--output',str(args.output),'--scene',str(args.scene.resolve()),
             '--conditions',condition['id'],'--single']
        if args.duration is not None:cmd += ['--duration',str(args.duration)]
        with (args.output/(condition['id']+'.log')).open('w') as stream:
            completed=subprocess.run(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        checkpoint=args.output/condition['id']/'checkpoint.json'
        return json.loads(checkpoint.read_text()) if checkpoint.exists() else {'id':condition['id'],'status':'FAILED','exit_code':completed.returncode}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(worker,selected):
            rows.append(result);(args.output/'results.json').write_text(json.dumps(rows,indent=2))
            print(result.get('condition',{}).get('id',result.get('id')),result['status'],flush=True)
    (args.output/'wall_clock.json').write_text(json.dumps({'elapsed_seconds':time.perf_counter()-started,'workers':args.workers},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'outputs/stage2b_20261103/runs')
    p.add_argument('--scene',type=Path,default=ROOT/'outputs/stage2_20261103/verified_ngsim/selected_window')
    p.add_argument('--conditions',nargs='+');p.add_argument('--workers',type=int,default=3)
    p.add_argument('--single',action='store_true');p.add_argument('--duration',type=float)
    main(p.parse_args())
