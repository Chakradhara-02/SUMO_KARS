'Measured Stage 2b evidence and plots; never selects outcomes by success.\n\nCommand: python tools/reports/stage2b_report.py'
import hashlib,json,sys,shutil,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.intent import braking_pose
from kars.research.dynamics import PointState
DATA=ROOT/'outputs/stage2b_20261103'
OUT=ROOT/'docs/reproduction_20261103/stage2b'
OLD=ROOT/'outputs/stage2_20261102/final'


def read(path):return json.loads(Path(path).read_text())
def delta(a,b,columns=('x','y','speed')):
    assert np.array_equal(a.timestamp,b.timestamp)
    return {c:float(np.max(np.abs(a[c]-b[c]))) for c in columns}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    summary={'seed':1211,'stage3_started':False,'exact_reproduction':False,
             'command':sys.argv,'static':[],'leads':[],'measured_runs':[]}
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    statics={}
    for v,color in zip((80,60,30),('tab:blue','tab:orange','tab:green')):
        folder=DATA/f'static_controlled/static_{v}';before=pd.read_csv(OLD/f'static_{v}kmh/ego.csv');after=pd.read_csv(folder/'ego.csv')
        statics[v]=after
        summary['static'].append({'cap_kmh':v,'before_after_max_delta':delta(before,after),
            'speed_min':float(after.speed.min()),'speed_max':float(after.speed.max()),
            'reachable_speed_upper_over_observed_roots':float(after.speed.max()+6),
            'metrics':read(folder/'metrics.json')})
        axes[0].plot(before.timestamp,before.speed*3.6,':',color=color,linewidth=3)
        axes[0].plot(after.timestamp,after.speed*3.6,color=color,label=f'{v} km/h: before dotted, after solid')
        axes[1].plot(after.x,after.speed*3.6,color=color,label=f'{v} km/h')
        after.to_csv(OUT/f'static_{v}_after.csv',index=False);summary['measured_runs'].append(str(folder.relative_to(ROOT)))
    summary['static_pair_max_speed_delta']={f'{a}_{b}':float(np.max(np.abs(statics[a].speed-statics[b].speed))) for a,b in ((80,60),(80,30),(60,30))}
    axes[0].set(xlabel='Time (s)',ylabel='Ego speed (km/h)',title='Corrected controlled-signal comparison');axes[0].legend(fontsize=7)
    axes[1].axvspan(420,450,color='gray',alpha=.12,label='Crosswalk');axes[1].set(xlabel='Front-bumper x (m)',ylabel='Ego speed (km/h)',title='Same initial scene, different posted caps');axes[1].legend(fontsize=7)
    fig.savefig(OUT/'static_profiles.png',dpi=160);plt.close(fig)

    folder=DATA/'construction_controlled/construction';ego=pd.read_csv(folder/'ego.csv');before=pd.read_csv(OLD/'construction_figure9/ego.csv');act=read(folder/'actuation.json')
    issued=[a for a in act if a['command_issued'] and 'remaining_offset' in a]
    worst=max(issued,key=lambda a:abs(a['remaining_offset']))
    summary['construction']={'before_after_max_delta':delta(before,ego),
        'final':ego.iloc[-1][['timestamp','x','y','speed']].to_dict(),
        'issued_commands':len(issued),'deadband_suppressed':sum(a['deadband_suppressed'] for a in act),
        'edge_suppressed':sum(a['edge_suppressed'] for a in act),
        'issued_with_remaining_offset_above_1cm':sum(abs(a['remaining_offset'])>.01 for a in issued),
        'worst_tracking_row':worst,'first_tracking_error_above_1cm':next(a for a in issued if abs(a['remaining_offset'])>.01),
        'mode_pairs':sorted({(a['before']['speed_mode'],a['before']['lane_change_mode']) for a in act}),
        'max_speed_lat':sorted({a['before']['max_speed_lat'] for a in act}),
        'lcAccelLat':sorted({a['before']['lcAccelLat'] for a in act}),
        'metrics':read(folder/'metrics.json')}
    summary['measured_runs'].append(str(folder.relative_to(ROOT)));ego.to_csv(OUT/'construction_after.csv',index=False)
    plans=read(folder/'plans.json');witness=read(DATA/'two_obstacle_witness_actual.json');states=np.array(witness['states'])
    fig,axes=plt.subplots(1,3,figsize=(14,4),layout='constrained')
    axes[0].plot(before.x,before.y,':',linewidth=4,label='Stage 2 executed');axes[0].plot(ego.x,ego.y,label='Stage 2b executed')
    axes[0].plot(states[:,0],states[:,2],'--',label='Analytic feasibility witness ONLY')
    for x,y in ((130,-7.5),(178,-13.5)):axes[0].add_patch(plt.Rectangle((x-3,y-3),6,6,color='salmon',alpha=.5))
    axes[0].set(xlim=(95,195),ylim=(-18,0),xlabel='Front-bumper x (m)',ylabel='Lateral y (m)',title='Two areas: witness is not executed');axes[0].legend(fontsize=7)
    axes[1].plot(ego.timestamp,ego.speed,label='Executed speed');axes[1].set(xlabel='Time (s)',ylabel='m/s',title='Stops before first area')
    axes[2].plot([a['time'] for a in issued],[a['requested_offset'] for a in issued],label='Requested shift')
    axes[2].plot([a['time'] for a in issued],[a['observed_y_delta'] for a in issued],label='Next-step shift')
    axes[2].set(xlabel='Command time (s)',ylabel='Lateral displacement (m)',title='Safe SUMO actuation limits');axes[2].legend(fontsize=7)
    fig.savefig(OUT/'construction_profiles.png',dpi=160);plt.close(fig)
    pd.DataFrame([{k:a.get(k) for k in ('time','requested_offset','observed_y_delta','remaining_offset','command_issued','deadband_suppressed','command_speed','observed_next_speed')} for a in act]).to_csv(OUT/'construction_actuation.csv',index=False)

    fig,axes=plt.subplots(2,2,figsize=(10,7),layout='constrained')
    for d,ax in zip((1,2,3,4),axes.flat):
        aroot=DATA/f'runs/lead_{d}_no_intent';broot=DATA/f'runs/lead_{d}_intent'
        a=pd.read_csv(aroot/'ego.csv');b=pd.read_csv(broot/'ego.csv');pa=read(aroot/'plans.json');pb=read(broot/'plans.json')
        traffic=pd.read_csv(broot/'traffic.csv');lead_rows=traffic[traffic.vehicle_id=='lead']
        initial=lead_rows.iloc[0].to_dict()
        first=pb[0];trajectory=first['trajectory'];lead=PointState(initial['x'],initial['speed'],initial['y'],0,initial['timestamp'])
        margin=min(braking_pose(lead,t,d,2.,2.)[0]-initial['length']-x
                   for t,x in zip(trajectory['time'],trajectory['x']))
        margins=[]
        for plan in pb:
            actor=lead_rows.iloc[int(np.argmin(abs(lead_rows.timestamp-plan['time'])))].to_dict()
            current=PointState(actor['x'],actor['speed'],actor['y'],0,actor['timestamp'])
            margins.extend(braking_pose(current,t,d,2.,2.)[0]-actor['length']-x for t,x in zip(plan['trajectory']['time'],plan['trajectory']['x']))
        braking=lead_rows[lead_rows.acceleration < -.1]
        row={'onset':d,'max_ego_delta':delta(a,b),'before_no_intent_delta':delta(pd.read_csv(OLD/f'lead_braking_{d}s/ego.csv'),a),
            'all_selected_trajectory_arrays_identical':all(x['trajectory']==y['trajectory'] for x,y in zip(pa,pb)),
            'first_corridor_area_no_intent':pa[0]['research']['corridor_area'],
            'first_corridor_area_intent':pb[0]['research']['corridor_area'],
            'first_plan_minimum_broadcast_longitudinal_clearance_m':margin,
            'all_plans_minimum_broadcast_longitudinal_clearance_m':min(margins),
            'observed_first_braking_time':float(braking.timestamp.iloc[0]),
            'observed_minimum_lead_acceleration':float(braking.acceleration.min()),
            'broadcast_counts':[p['research']['braking_intent_count'] for p in pb],
            'no_broadcast_counts':[p['research']['braking_intent_count'] for p in pa],
            'no_intent_metrics':read(aroot/'metrics.json'),'intent_metrics':read(broot/'metrics.json')}
        summary['leads'].append(row);summary['measured_runs'] += [str(aroot.relative_to(ROOT)),str(broot.relative_to(ROOT))]
        ax.plot(a.timestamp,a.speed*3.6,label='No intent',linewidth=3);ax.plot(b.timestamp,b.speed*3.6,'--',label='Broadcast')
        ax.axvline(d,color='gray',alpha=.7);ax.set(xlabel='Time (s)',ylabel='Ego speed (km/h)',title=f'Onset {d} s: paired seed 1211');ax.legend(fontsize=8)
        a.to_csv(OUT/f'lead_{d}_no_intent.csv',index=False);b.to_csv(OUT/f'lead_{d}_intent.csv',index=False)
    fig.savefig(OUT/'lead_profiles.png',dpi=160);plt.close(fig)

    probes=read(DATA/'plan_actual/plan_only.json');summary['plan_only']={'cases':len(probes),
        'trajectories_feasible':sum(p['trajectory_feasible'] for p in probes),
        'second_area_pairs':[{'speed':probes[i]['speed'],'distance':probes[i]['distance_to_inflated_first_front'],
            'initial_y':probes[i]['initial_y'],'same_feasibility':probes[i]['trajectory_feasible']==probes[i+1]['trajectory_feasible'],
            'same_trajectory':probes[i]['states']==probes[i+1]['states']} for i in range(0,28,2)]}
    summary['graph_witness']=read(DATA/'graph_witness.json')
    summary['minimum_braking']=[{k:v for k,v in x.items() if k!='witness'} for x in read(DATA/'minimum_braking.json')['rows']]
    summary['two_obstacle_witness']={k:v for k,v in witness.items() if k not in ('states','controls_ay')}
    tree=ET.parse(DATA/'pytest.xml');suite=tree.getroot().find('testsuite');summary['pytest']=dict(suite.attrib)
    summary['javascript_log_tail']=(ROOT/'outputs/stage2b_js_tests.log').read_text(encoding='utf-8')[-180:]
    summary['input_hash_checks']=[]
    for relative in summary['measured_runs']:
        folder=ROOT/relative;m=read(folder/'manifest.json');c=m['research_config'];inputs=m['input_hashes']
        files={'routes':folder/'traffic.rou.xml','environment':folder/'environment.add.xml','network':Path(c.get('network_file',ROOT/'sumo/network/road.net.xml')),
               'ontology':ROOT/'knowledge_graph/ontology/research.ttl','research_config':ROOT/'research_config.yaml'}
        summary['input_hash_checks'].append({'run':relative,**{k:sha(p)==inputs[k] for k,p in files.items()}})
    summary['source_sha256']=read(DATA/'runs/lead_1_intent/checkpoint.json')['source_sha256']
    summary['analysis_tools_sha256']={str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'tools').glob('stage2b_*.py'))}
    assert all(sha(ROOT/p)==h for p,h in summary['source_sha256'].items()),'Source drift'
    assert all(all(v for k,v in x.items() if k!='run') for x in summary['input_hash_checks']),'Input drift'
    for name,source in {'caps_before.json':DATA/'plan_before/initial.json','caps_after.json':DATA/'plan_actual/initial.json',
        'plan_only.json':DATA/'plan_actual/plan_only.json','minimum_lookahead.json':DATA/'plan_actual/minimum_lookahead.json',
        'graph_witness.json':DATA/'graph_witness.json','two_obstacle_witness.json':DATA/'two_obstacle_witness_actual.json',
        'minimum_braking.json':DATA/'minimum_braking.json',
        'pytest.xml':DATA/'pytest.xml','javascript.log':ROOT/'outputs/stage2b_js_tests.log',
        'regression_before.log':ROOT/'outputs/stage2b_before_tests.log',
        'pytest.log':ROOT/'outputs/stage2b_full_tests.log'}.items():shutil.copyfile(source,OUT/name)
    summary['evidence_sha256']={p.name:sha(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.suffix in ('.json','.csv','.xml','.png') and p.name!='summary.json'}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps({k:summary[k] for k in ('static_pair_max_speed_delta','plan_only','construction')},indent=2))


if __name__=='__main__':main()
