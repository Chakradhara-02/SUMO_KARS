"""Checkpointed native trial. Command: python tools/campaigns/native.py --spec FILE."""
import argparse,json,sys,time,traceback,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,commit,hashes
from tools.reports.axis_metrics import road_axis_metrics
from kars.research.sumo import prepare_offline,InitializationError
from kars.research.stage2 import prepare_stage2_network,paper_construction_areas
from kars.simulation import run_simulation


def trial_folder(spec):
    parts=[spec['campaign'],spec['condition'],spec['method'],str(spec['seed'])]
    if not all(re.fullmatch(r'[A-Za-z0-9_-]+',str(p)) for p in parts):raise ValueError('Invalid trial path component')
    return ROOT.joinpath('results','raw',*parts)


def execute(spec):
    folder=trial_folder(spec)
    checkpoint=folder/'checkpoint.json';source=hashes()
    if checkpoint.exists():
        previous=json.loads(checkpoint.read_text())
        if previous['source_sha256']!=source:raise RuntimeError('Source drift: use new campaign ID')
        if json.dumps(previous['spec'],sort_keys=True)!=json.dumps(spec,sort_keys=True):raise RuntimeError('Trial specification drift: use new campaign ID')
        return previous
    folder.mkdir(parents=True,exist_ok=True)
    config=spec['overrides'];stage=ROOT/'docs/reproduction_20261103'/spec['stage']
    cache=stage/f"offline_{config.get('steps',30)}.json"
    if spec.get('offline_cache_tag'):
        tag=spec['offline_cache_tag']
        if not re.fullmatch(r'[A-Za-z0-9_-]+',tag):raise ValueError('Invalid cache tag')
        cache=stage/f"offline_{config.get('steps',30)}_{tag}.json"
    if not cache.exists():prepare_offline(cache,config)
    started=time.perf_counter();row={'spec':spec,'commit':commit(),'command':sys.argv,'source_sha256':source,
        'simulated_limit_seconds':spec['duration'],'simulated_seconds':None,'arrived':None,'termination':'worker_error'}
    save(folder/'inputs.json',row)
    try:
        metrics=run_simulation(spec.get('scenario','static'),'research',seed=spec['seed'],duration=spec['duration'],
            output=folder,make_plots=False,gui=spec.get('gui',False),
            config_overrides={'research_cache':str(cache),'research_overrides':config})
        import pandas as pd
        samples=pd.read_csv(folder/'ego.csv')
        metrics['sumo_forward_acceleration_rms']=metrics['acceleration_rms'];metrics['sumo_forward_max_jerk']=metrics['max_jerk']
        metrics.update(road_axis_metrics(samples.speed,samples.heading,samples.timestamp))
        metrics['comfort_metric_scope']='road-axis finite differences from executed speed/heading; original SUMO forward statistics preserved separately'
        save(folder/'metrics.json',metrics)
        full_route = spec.get('full_route', False)
        row.update(status='DONE', metrics=metrics,
                   simulated_limit_seconds=spec['duration'],
                   simulated_seconds=metrics.get('final_time'),
                   arrived=bool(metrics['arrived']),
                   termination=metrics['end_reason'])
        if full_route and metrics['end_reason']=='cancelled':
            row.update(status='CENSORED', error='cooperative wall stop')
        elif full_route and not metrics['compliant_success']:
            reason = 'arrival with collision or rule violation' if metrics['arrived'] else 'no arrival'
            if not metrics['arrived'] and samples.speed.iloc[-1] < 0.1:
                reason += '; ego stationary at final sample'
            if not metrics['arrived'] and not samples.planner_feasible.iloc[-1]:
                reason += '; controller fallback at final sample'
            if not metrics['arrived'] and config.get('experiment',{}).get('kind')=='green_to_red':
                reason += '; configured terminal signal phase is red'
            row.update(status='FAILED', error=reason)
            if metrics['end_reason']=='demand_exhausted' and not metrics['collision_events']:
                row.update(termination='simulator_failure',error='demand exhausted before destination arrival')
    except Exception as error:
        (folder/'error.txt').write_text(traceback.format_exc(),encoding='utf-8');row.update(status='FAILED',error=str(error))
        if isinstance(error,InitializationError):
            row.update(termination='initialization_error',initialization=error.evidence,
                       simulated_seconds=error.evidence['observation_time'])
    row['wall_seconds']=time.perf_counter()-started
    if source!=hashes():row.update(status='FAILED',error='Source changed during measurement',termination='worker_error')
    save(checkpoint,row);return row


def base(kind,stage):
    six=kind=='construction';folder=ROOT/'docs/reproduction_20261103'/stage/'network6'
    net=folder/'paper.net.xml'
    if six and not net.exists():prepare_stage2_network(folder,6,3.)
    scene=ROOT/'outputs/stage2_20261103/verified_ngsim/selected_window'
    if not (scene/'selection.json').is_file():
        scene=ROOT/'docs/reproduction_20261103/stage5/initial_scene'
        meta=json.loads((scene/'selection.json').read_text(encoding='utf-8'))
        actual=hashlib.sha256((scene/'trajectory_si.csv').read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        if actual!=meta['initial_csv_sha256']:raise ValueError('Portable initial-scene digest mismatch')
    config={'steps':60 if kind in ('lead_braking','red_to_green','green_to_red') else 30,'dt':.1,'grid':1.,
        'paper_scenario':True,'experiment':{'kind':kind,'paper_scenario':True},'emergency_relax_infrastructure':False,
        'record_reachable_graphs':False,'record_actuation':True,'ngsim_scene_dir':str(scene),
        'scene_translation_x':0. if six else 280. if kind=='static_speed' else 340.,
        'network_file':str(net if six else ROOT/'sumo/network/road.net.xml'),
        'road_lanes':6 if six else 3,'lane_width':3. if six else 3.2,'road_ymin':-18. if six else -9.6,
        'road_ymax':0.,'road_center_y':-9. if six else -4.8,'rule_speed_tolerance':1e-6}
    if six:config.update(ego_target_lane=2,paper_construction=paper_construction_areas());config['experiment'].update(length=6.,width=6.)
    return config


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--spec',type=Path,required=True)
    result=execute(json.loads(parser.parse_args().spec.read_text()));print(json.dumps(result,default=str))
