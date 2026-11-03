'Qualitative Stage 2 assessment from observed CSVs, never fitted to the paper.\n\nCommand: python tools/reports/stage2_report.py'
import argparse,collections,hashlib,json,sys
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.stage2 import stage2_conditions


def read(path):return json.loads(path.read_text())


def changes(values):return int(np.count_nonzero(np.diff(np.asarray(values,dtype=float))))


def verify_evidence(runs,conditions):
    """Reject changed code, altered inputs, stale checkpoints or mixed scenes."""
    recorded=read(runs/'conditions.json')
    if recorded['conditions']!=conditions:raise ValueError('Stage 2 condition definitions changed')
    checked={}
    for name,expected in recorded['source_sha256'].items():
        actual=hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
        if actual!=expected:raise ValueError('Measurement source changed: '+name)
        checked[name]=actual
    scene=Path(recorded['scene']);selection=read(scene/'selection.json')
    raw=Path(selection['source_path'])
    if not raw.is_file():raise ValueError('Raw NGSIM source unavailable for verification')
    raw_hash=hashlib.sha256(raw.read_bytes()).hexdigest()
    if raw_hash!=selection['source_sha256']:raise ValueError('Raw NGSIM hash changed')
    trials=[]
    for condition in conditions:
        folder=runs/condition['id'];checkpoint=read(folder/'stage2_checkpoint.json')
        inputs=read(folder/'stage2_inputs.json');manifest=read(folder/'manifest.json')
        overrides=inputs['overrides']
        if checkpoint['id']!=condition['id'] or checkpoint['seed']!=condition['seed'] or inputs['seed']!=condition['seed']:
            raise ValueError('Checkpoint ID/seed mismatch: '+condition['id'])
        if overrides['experiment']!=condition['experiment'] or overrides['steps']!=condition['steps']:
            raise ValueError('Checkpoint condition mismatch: '+condition['id'])
        if overrides.get('emergency_relax_infrastructure') is not False:
            raise ValueError('Infrastructure relaxation enabled: '+condition['id'])
        if manifest['ngsim']['source_sha256']!=raw_hash or not manifest['ngsim']['raw_hash_verified']:
            raise ValueError('Unverified NGSIM scene: '+condition['id'])
        paths={'routes':folder/'traffic.rou.xml','environment':folder/'environment.add.xml',
               'network':Path(overrides['network_file']),'research_config':ROOT/'research_config.yaml',
               'ontology':ROOT/'knowledge_graph/ontology/research.ttl',
               'offline_cache':runs/f"offline_{condition['steps']}.json"}
        hashes={}
        for key,path in paths.items():
            actual=hashlib.sha256(path.read_bytes()).hexdigest()
            if actual!=manifest['input_hashes'][key]:raise ValueError('Trial input changed: '+condition['id']+'/'+key)
            hashes[key]=actual
        if read(folder/'metrics.json')!=checkpoint['metrics']:raise ValueError('Checkpoint metrics changed: '+condition['id'])
        trials.append({'id':condition['id'],'seed':condition['seed'],'input_sha256':hashes})
    return {'source_sha256':checked,'raw_source_sha256':raw_hash,'scene':str(scene),
            'selection_sha256':hashlib.sha256((scene/'selection.json').read_bytes()).hexdigest(),
            'selected_csv_sha256':hashlib.sha256((scene/'trajectory_si.csv').read_bytes()).hexdigest(),
            'verified_trials':trials}


def analyze(folder,condition):
    checkpoint=read(folder/'stage2_checkpoint.json')
    if checkpoint['status']!='MEASURED':return {**checkpoint,'assessment':'FAILED execution'}
    data=pd.read_csv(folder/'ego.csv');traffic=pd.read_csv(folder/'traffic.csv')
    plans=read(folder/'plans.json');manifest=read(folder/'manifest.json');inputs=read(folder/'stage2_inputs.json')
    kind=condition['experiment']['kind']
    row={**checkpoint,'steps':condition['steps'],'observed_samples':len(data),
        'initial_speed':float(data.speed.iloc[0]),'minimum_speed':float(data.speed.min()),
        'maximum_speed':float(data.speed.max()),'final_x':float(data.x.iloc[-1]),'final_y':float(data.y.iloc[-1]),
        'actual_lane_changes':changes(data.lane),'lateral_excursion_m':float(data.y.max()-data.y.min()),
        'replans':len(plans),'observed_dt_median':float(data.timestamp.diff().dropna().median()),
        'observed_replan_period_median':float(np.median(np.diff([p['time'] for p in plans]))) if len(plans)>1 else None,
        'plan_failure_reasons':dict(collections.Counter(p['research']['reason'] for p in plans if p['emergency'])),
        'max_planned_lane_changes':max((changes(p['trajectory']['lane']) for p in plans if p.get('trajectory')),default=0),
        'ngsim_included':len(manifest['ngsim']['included']),'ngsim_excluded':manifest['ngsim']['excluded'],
        'raw_source_sha256':manifest['ngsim']['source_sha256'],'raw_hash_verified':manifest['ngsim']['raw_hash_verified'],
        'road_lanes':inputs['overrides']['road_lanes'],'lane_width_m':inputs['overrides']['lane_width'],
        'source_initial_vy':manifest['ngsim']['initial_measured_vy'],'sumo_initial_vy':manifest['ngsim']['initial_sumo_vy']}
    if kind=='static_speed':
        zone=data[data.x.between(420,450)];cap=condition['experiment']['cap_mps']
        row.update(crosswalk_samples=len(zone),crosswalk_max_speed=float(zone.speed.max()) if len(zone) else None,
                   crosswalk_below_cap=bool(len(zone) and zone.speed.max()<=cap+1e-6),
                   no_deceleration=bool(data.speed.min()>=data.speed.iloc[0]-1e-6))
        row['assessment']='consistent below-limit crossing' if cap<10 and row['crosswalk_below_cap'] else 'assess with paired profiles'
    elif kind=='construction':
        areas=inputs['overrides']['paper_construction'];rear=data.x.iloc[-1]-data.length.iloc[-1]
        row['cleared_areas']=[a['name'] for a in areas if rear>a['center'][0]+a['length']/2]
        row['assessment']='consistent two lane changes and both areas cleared' if len(row['cleared_areas'])==2 and row['actual_lane_changes']>=2 else 'INCONSISTENT: two-lane-change traversal not observed'
        actors=traffic[traffic.vehicle_id.isin([a['name'] for a in areas])]
        row['physical_construction_actors']=actors.groupby('vehicle_id').agg(first_seen=('timestamp','min'),
            x=('x','first'),y=('y','first'),length=('length','first'),width=('width','first')).reset_index().to_dict('records')
    elif kind in ('red_to_green','green_to_red'):
        delay=condition['experiment']['switch_seconds'];before,after=('r','g') if kind=='red_to_green' else ('g','r')
        observed=traffic[traffic.traffic_light.notna()].copy()
        observed['color']=observed.traffic_light_state.str.lower()
        before_rows=observed[observed.timestamp<delay-1e-9];after_rows=observed[observed.timestamp>=delay-1e-9]
        mismatches=int((before_rows.color!=before).sum()+(after_rows.color!=after).sum())
        changed=after_rows[after_rows.color==after]
        row.update(scheduled_switch=delay,first_observed_after_color=float(changed.timestamp.min()) if len(changed) else None,
                   signal_mismatch_observations=mismatches,before_observations=len(before_rows),after_observations=len(after_rows))
        row['event_verified']=bool(len(before_rows) and len(after_rows) and mismatches==0)
        row['assessment']='specified signal transition verified' if row['event_verified'] else 'FAILED/NOT OBSERVED signal transition'
    elif kind=='lead_braking':
        delay=condition['experiment']['onset_seconds'];events=read(folder/'timeline.json')
        braking=[e for e in events if e['kind']=='braking' and 'onset' in e]
        lead=traffic[traffic.vehicle_id=='lead'];prior=lead[lead.timestamp<delay];later=lead[lead.timestamp>=delay+2-1e-9]
        row.update(scheduled_braking=delay,observed_braking_event=braking[0]['time'] if braking else None,
            lead_speed_before=float(prior.speed.iloc[-1]) if len(prior) else None,
            lead_min_after=float(later.speed.min()) if len(later) else None,
            ego_advance_lane_changes=changes(data.loc[data.timestamp<delay,'lane']),
            lead_forecast_model='constant velocity; no pre-onset braking schedule in occupancy forecast')
        row['event_verified']=bool(braking and abs(braking[0]['time']-delay)<1e-6 and len(prior) and len(later) and later.speed.min()<prior.speed.iloc[-1])
        row['assessment']='specified lead-braking event verified' if row['event_verified'] else 'FAILED/NOT OBSERVED lead braking'
    elif kind=='crosswalk_vru':
        active=data[data.pedestrian_active==1]
        blocked=sum(count for p in plans for source,count in p['research']['rejected_by_source'].items() if 'crosswalk_vru_standin' in source)
        queries=sum(any(c['category']=='Pedestrian' and c['protected'] for c in p['constraints']) for p in plans)
        spec=inputs['overrides']['pedestrian_standin'];candidate=traffic[traffic.timestamp.between(spec['begin'],spec['finish'],inclusive='left')].copy()
        py=spec['y_start']+spec['vy']*(candidate.timestamp-spec['begin']);half=spec['size']/2
        contact=(candidate.x>=spec['x']-half)&(candidate.x-candidate.length<=spec['x']+half)&(abs(candidate.y-py)<=(candidate.width+spec['size'])/2)
        row.update(standin_active_observations=len(active),pedestrian_constraint_replans=queries,
            pedestrian_rejected_cells=blocked,sampled_all_vehicle_contact_observations=int(contact.sum()),
            sampled_contact_vehicles=sorted(candidate.loc[contact,'vehicle_id'].unique().tolist()))
        row['assessment']='protected stand-in restriction exercised' if len(active) and queries and blocked else 'FAILED/NOT EXERCISED protected stand-in'
    return row


def plots(runs,out):
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'figure.dpi':120})
    fig,ax=plt.subplots(figsize=(9,4.5))
    for speed,color,style,width in [(80,'#5946a8','-',3.5),(60,'#d58225','--',1.6),(30,'#167c83','-',2)]:
        d=pd.read_csv(runs/f'static_{speed}kmh/ego.csv');ax.plot(d.timestamp,d.speed,label=f'{speed} km/h condition',color=color,ls=style,lw=width)
    ax.axhline(30/3.6,color='#167c83',ls=':',label='30 km/h limit')
    ax.set(xlabel='Simulation time (s)',ylabel='Measured ego speed (m/s)',title='Static crosswalk: frozen parameters and one NGSIM initial scene')
    ax.legend(ncol=2,fontsize=9);ax.grid(alpha=.2);fig.tight_layout();fig.savefig(out/'static_speed.png');plt.close(fig)
    d=pd.read_csv(runs/'construction_figure9/ego.csv');inputs=read(runs/'construction_figure9/stage2_inputs.json')
    fig,(ax,bx)=plt.subplots(2,1,figsize=(10,6.5),gridspec_kw={'height_ratios':[2,1]})
    for y in np.arange(-18,1,3):ax.axhline(y,color='#9fa9b2',ls='--',lw=.7)
    for area in inputs['overrides']['paper_construction']:
        x,y=area['center'];ax.add_patch(Rectangle((x-3,y-3),6,6,color='#cb5558',alpha=.8));ax.text(x,y,area['name'].replace('_',' '),ha='center',fontsize=8)
    ax.plot(d.x,d.y,color='#167c83',lw=2.5,label='Measured ego front reference')
    ax.scatter([d.x.iloc[0],d.x.iloc[-1]],[d.y.iloc[0],d.y.iloc[-1]],color=['#3261bb','#212b3a'],s=35,zorder=4)
    ax.set(xlim=(90,200),ylim=(-18,0),xlabel='Road x (m)',ylabel='Road y (m)',title='Fig. 9 reconstruction: measured ego motion');ax.legend()
    bx.plot(d.timestamp,d.speed,color='#167c83');bx.set(xlabel='Simulation time (s)',ylabel='Speed (m/s)');bx.grid(alpha=.2)
    fig.tight_layout();fig.savefig(out/'construction.png');plt.close(fig)
    for kind,delays in [('red_to_green',range(1,7)),('green_to_red',range(1,5)),('lead_braking',range(1,5))]:
        fig,axes=plt.subplots(3 if kind=='red_to_green' else 2,2,figsize=(10,8 if kind=='red_to_green' else 6),sharex=True,sharey=True)
        for ax,delay in zip(axes.flat,delays):
            name=f'{kind}_{delay}s';d=pd.read_csv(runs/name/'ego.csv')
            ax.plot(d.timestamp,d.speed,color='#5946a8',label='Measured ego')
            if kind=='lead_braking':
                traffic=pd.read_csv(runs/name/'traffic.csv');lead=traffic[traffic.vehicle_id=='lead'];ax.plot(lead.timestamp,lead.speed,ls='--',color='#d58225',label='Scripted lead')
            ax.axvline(delay,color='#cb5558',ls=':',label='Scheduled event');ax.set_title(f'{delay} s event');ax.grid(alpha=.2)
            ax.set(xlabel='Simulation time (s)',ylabel='Speed (m/s)')
        axes.flat[0].legend(fontsize=8);fig.suptitle(kind.replace('_',' ').title()+': reconstruction only; no RS baseline comparison',y=.99)
        fig.tight_layout(rect=(0,0,1,.96));fig.savefig(out/(kind+'.png'));plt.close(fig)
    d=pd.read_csv(runs/'crosswalk_vru/ego.csv')
    fig,(ax,bx)=plt.subplots(2,1,figsize=(9,6),sharex=True)
    ax.plot(d.timestamp,d.speed,color='#167c83');ax.set(ylabel='Measured speed (m/s)',title='Protected crossing stand-in: separate from SUMO person simulation')
    active=d.pedestrian_active==1;bx.plot(d.timestamp,d.y,label='Ego y');bx.plot(d.loc[active,'timestamp'],d.loc[active,'pedestrian_y'],label='Stand-in y')
    bx.set(xlabel='Simulation time (s)',ylabel='Lateral position (m)');bx.legend();fig.tight_layout();fig.savefig(out/'crosswalk_vru.png');plt.close(fig)


def write_checkpoint(out,runs,rows,summary,args):
    manifest=read(runs/'conditions.json');defaults=manifest['defaults']
    static=[r for r in rows if r['id'].startswith('static')]
    construction=next(r for r in rows if r['id']=='construction_figure9')
    vru=next(r for r in rows if r['id']=='crosswalk_vru')
    tests={}
    if args.pytest_xml:
        suite=ET.parse(args.pytest_xml).getroot().find('testsuite')
        tests['full_suite']=dict(suite.attrib)
    if args.additional_tests_xml:
        suite=ET.parse(args.additional_tests_xml).getroot().find('testsuite')
        tests['additional_report_tests']=dict(suite.attrib)
    if args.js_log:
        tests['javascript_passed']=int(next(line.split()[-1] for line in args.js_log.read_text(encoding='utf-8').splitlines() if ' pass ' in line))
    (out/'test_results.json').write_text(json.dumps(tests,indent=2))
    lines=['# Stage 2 checkpoint: scenario fidelity','',
        f'Report verified on {args.report_date}, branch research-reproduction. Source implementation: commit 68798d7. Planning seed: '+str(summary['seed'])+'.','',
        '**Stage 2 is evaluated with failures. The complete paper behavior has not been reproduced.** Stages 3-6 have not started. This is a qualitative reconstruction using the paper as the sole author reference, not exact reproduction.','',
        '## Evidence and provenance','',
        f"All {summary['measured_conditions']} checkpointed event windows already existed when this continuation began. This report freshly recomputes their measurements from CSVs, plans and event logs; it does not claim they were all newly simulated during report generation. No completed result was discarded or selected for success. Source hashes, raw data, per-trial network/routes/environment/cache/config/ontology hashes and checkpoint metrics are verified by the report tool before publication.",'',
        'The raw export was freshly re-extracted with the original selector in this continuation. See scene_reverification.json: the selected data match the checkpoint scene exactly. The former raw-source mismatch is resolved through this new explicitly hashed selection; the older selection was not silently rewritten. The source subset and road map are reconstructed and are not the authors\' processed scenes.','',
        f"The adapter includes {rows[0]['ngsim_included']} initial vehicles including ego. Exclusions are explicit: {rows[0]['ngsim_excluded']}. The measured source ego transverse velocity is {rows[0]['source_initial_vy']:.12g} m/s; the SUMO initialization uses {rows[0]['sumo_initial_vy']:.12g} m/s because actors initially face their lane direction. Source positions/speeds/dimensions are retained subject to documented rigid translations and lane mapping.",'',
        'Reference traffic mode remains NGSIM-derived initial scenes with IDM/MOBIL background evolution. There is no recorded-trajectory replay. Lead braking is an explicitly added exogenous actor/event. The crossing stand-in is an explicitly added semantic/POI actor. Neither is presented as an original recorded NGSIM event.','',
        '## Item status','',
        '| Item | Result |','|---|---|',
        '| 2.1 Static | INCONSISTENT/PARTIAL: 80 km/h decelerates; 60 km/h is identical to 80; 30 km/h crosses below its limit. |',
        '| 2.2 Construction | INCONSISTENT: no actual lane change and neither construction area cleared. |',
        f"| 2.3 Dynamic | Event setup verified: {summary['signal_events_verified']} signal transitions and {summary['braking_events_verified']} braking onsets. Advance lane-change cases: {summary['lead_conditions_with_advance_lane_change']}. Paper's anticipatory behavior/speed/jerk comparisons remain unreproduced. |",
        '| 2.4 Vulnerable road user | Protected moving stand-in exercised. A native SUMO person and an ethical-conflict priority comparison remain unsupported. |','',
        '## Static speed profiles: Fig. 8 comparison','',
        '| Condition | Initial speed (m/s) | Minimum speed (m/s) | Crossing samples | Maximum crossing speed (m/s) | Assessment |',
        '|---|---:|---:|---:|---:|---|']
    for r in static:
        lines.append(f"| {r['id']} | {r['initial_speed']:.6f} | {r['minimum_speed']:.6f} | {r['crosswalk_samples']} | {r['crosswalk_max_speed']:.6f} | {r['assessment']} |")
    reachable_max=max(r['maximum_speed'] for r in static[:2])+defaults['acceleration_upper'][0]*defaults['dt']*static[0]['steps']
    lines += ['',f"The maximum paired 80-versus-60 speed difference is **{summary['max_80_60_speed_difference']:.12g} m/s** on identical observed time grids. Their limits differ correctly; their observed speeds do not. The observed maximum speed plus maximum longitudinal acceleration over the planning horizon is {reachable_max:.6f} m/s, below the 60 km/h cap ({60/3.6:.6f} m/s). Thus neither high cap binds this initial scene's horizon. This helps explain the missing distinction; it is not evidence that the cap bug remains. No initial speed or objective weight was altered to manufacture Fig. 8's separation.",'',
        'At 80 km/h, the observed slowing contradicts the paper\'s no-deceleration example. The speed profiles also show execution ripples. Full causal separation of the midpoint cost, replanning, background traffic and controller tracking has not been established. The 30 km/h below-limit observation is a limited qualitative match, not full scenario equivalence.','',
        '![Static measured speeds](static_speed.png)','',
        '## Construction: Figs. 9-10','',
        'The paper\'s illustrated road has six lanes and two 6 m by 6 m construction areas. The reconstruction uses six 3 m lanes and rigidly translates the illustrated centers. It is separate from Table I\'s ambiguous large-area comparison. The ego is still seeded from the NGSIM snapshot rather than the unpublished author initial state. Both obstructions are physical stopped SUMO vehicles as well as queried construction geometry.','',
        f"Observed lane changes: **{construction['actual_lane_changes']}**; maximum lane changes in any planned trajectory: **{construction['max_planned_lane_changes']}**. Areas cleared: **{len(construction['cleared_areas'])}**. Final front-reference x={construction['final_x']:.6f} m; minimum speed={construction['minimum_speed']:.6f} m/s; lateral excursion={construction['lateral_excursion_m']:.6f} m. Planned maneuvers were not realized as the paper's two-lane-change traversal. The vehicle stops before the first obstruction. A safe stop is not counted as a completed traversal.",'',
        f"Failed-plan reasons: {construction['plan_failure_reasons']}. Sample-wise planner feasibility is {construction['metrics']['planner_feasible_fraction']:.6f}. The mismatch between a planned maneuver and executed motion remains unresolved; this report does not attribute it solely to weights, remove safety checks, or tune a lane change into existence.",'',
        '![Construction measured motion](construction.png)','',
        '## Dynamic event sweeps','',
        '| Condition | Scheduled event (s) | Observed event (s) | Event verified | Sample feasibility | Fallback samples |',
        '|---|---:|---:|---|---:|---:|']
    for r in rows:
        if 'event_verified' not in r:continue
        scheduled=r.get('scheduled_switch',r.get('scheduled_braking'))
        observed=r.get('first_observed_after_color',r.get('observed_braking_event'))
        lines.append(f"| {r['id']} | {scheduled} | {observed} | {r['event_verified']} | {r['metrics']['planner_feasible_fraction']:.6f} | {r['metrics']['controller_intervention_samples']} |")
    lines += ['',
        'Signal checks compare observed main-route traffic-light colors on both sides of each scheduled boundary. Braking checks compare the event log and actual lead speed before/after the onset. These prove event execution, not reproduction of the paper\'s KARS-versus-RS performance curves or Tables II-IV. Green-to-red runs include rejected geometry/input-validation plans and controller fallback; those failures are retained in the data.','',
        f"Lead-braking cases with an actual advance lane change: **{summary['lead_conditions_with_advance_lane_change']}**. The paper describes advance lane changes in its emergency-braking discussion (Fig. 15 / Section V-C); that behavior was not observed here. Signal schedules are exposed to the KG in advance, but vehicle occupancy forecasts still use measured constant velocity. The scripted future lead-braking onset is not incorporated into pre-onset occupancy forecasts. Event timing is therefore supported while that anticipatory mechanism remains incomplete. Actual lead speeds are plotted; commanding a zero target does not imply the actuator reached zero.",'',
        '![Red-to-green measured speeds](red_to_green.png)','',
        '![Green-to-red measured speeds](green_to_red.png)','',
        '![Lead-braking measured speeds](lead_braking.png)','',
        '## Protected crossing stand-in','',
        f"Active observed frames: {vru['standin_active_observations']}; replans containing a protected Pedestrian restriction: {vru['pedestrian_constraint_replans']}; reachable cells rejected by the stand-in: {vru['pedestrian_rejected_cells']}. Sampled vehicle/stand-in contact observations: {vru['sampled_all_vehicle_contact_observations']}. All detected vehicle IDs are recorded in measured_results.json.",'',
        'The stand-in follows its declared crossing motion, is queried as a protected Pedestrian, appears as a SUMO POI and participates in the Python IDM obstacle decisions. It is not a native SUMO person and therefore does not receive an independent SUMO pedestrian collision guarantee. Zero sampled contacts do not prove continuous physical separation. The protected prohibition is operational; a dilemma requiring preference over infrastructure was not demonstrated.','',
        '![Crossing stand-in](crosswalk_vru.png)','',
        '## Metrics and failures retained','',
        '| Condition | Window (s) | Mean speed (m/s) | Ax RMS (m/s²) | Max measured jerk (m/s³) | Replans | Feasible sample fraction |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        m=r['metrics']
        lines.append(f"| {r['id']} | {r['duration_seconds']:g} | {m['average_speed']:.6f} | {m['acceleration_rms']:.6f} | {m['max_jerk']:.6f} | {r['replans']} | {m['planner_feasible_fraction']:.6f} |")
    lines += ['',
        f"Conditions with reported ego-involving SUMO collisions: {summary['conditions_with_collision_events']}; with supported-rule violations: {summary['conditions_with_rule_violations']}; with controller fallback: {summary['conditions_with_controller_fallback']}; with thresholded execution-deviation samples: {summary['conditions_with_execution_deviation']}. Strict successful arrivals: {summary['strict_successful_arrivals']}. The windows end before route completion. MEASURED means the event-window execution completed, not that the planner passed a driving trial or matched the paper.",'',
        'Execution-deviation samples are not a directly instrumented SUMO-intervention count. Minimum clearance and confidence intervals remain Stage 4 work. Each condition has one seed and the means above are temporal sample means, not multi-trial performance estimates. No pass-rate confidence interval or comparison baseline is invented here.','',
        f"Stored wall-clock record: {summary['wall_clock']}. The serial invocation time and summed per-condition times are different quantities because some conditions were harvested from workers and checkpoints. They do not establish a total end-to-end campaign elapsed time or paper-hardware speed comparison.",'',
        '## Parameters, commands and validation','',
        f"Frozen alpha={defaults['alpha']}; beta={defaults['beta']}; merge threshold={defaults['merge_threshold']}; objective reading={defaults['trajectory_objective_reading']}; background model={defaults['background_model']}. The full defaults, IDM/MOBIL values, lane mapping and rigid translations are in conditions.json and each stage2_inputs.json. These values were not fitted to observed/published curves. Infrastructure relaxation remains false in every condition.",'',
        f"Observed median sampling intervals range from {min(r['observed_dt_median'] for r in rows):.12g} to {max(r['observed_dt_median'] for r in rows):.12g} s. Observed median replan intervals range from {min(r['observed_replan_period_median'] for r in rows):.12g} to {max(r['observed_replan_period_median'] for r in rows):.12g} simulation seconds. Planning horizons are {sorted(set(r['steps'] for r in rows))} steps. The simulated replanning cadence does not establish a real-time wall-clock deadline; Stage 6 performance work remains pending.",'',
        'The main run commands are recorded in outputs/stage2_20261102/final/conditions.json and outputs/stage2_20261102/workers/dispatch.json. The following resume command preserves completed checkpoints; it does not force a rerun or alter outcomes:','',
        '```powershell\n$env:OPENBLAS_NUM_THREADS="1"\n$env:OMP_NUM_THREADS="1"\n$env:PYTHONHASHSEED="0"\npython tools/campaigns/stage2_run.py --output outputs/stage2_20261102/final --scene outputs/stage2_20261102/ngsim/selected_window\n```','',
        'Fresh analysis/test commands in this continuation:','',
        '```powershell\npython tools/campaigns/ngsim_dataset.py C:/Users/srini/Downloads/export.csv --output outputs/stage2_20261103/verified_ngsim --location peachtree --origin 1163030300 --vehicle 21 --start-frame 88 --frames 31 --section 1 --direction 2\npython -m pytest -q --junitxml=outputs/stage2_20261103_pytest.xml\npython -m pytest tests/test_stage2_reporting.py -q --junitxml=outputs/stage2_20261103_guard_tests.xml\nnode --test tests/*.test.mjs > outputs/stage2_20261103_js.log 2>&1\npython tools/reports/stage2_report.py --runs outputs/stage2_20261102/final --output docs/reproduction_20261103/stage2 --pytest-xml outputs/stage2_20261103_pytest.xml --additional-tests-xml outputs/stage2_20261103_guard_tests.xml --js-log outputs/stage2_20261103_js.log\n```','',
        'A fresh reduced native run is separately recorded under outputs/stage2_20261103/smoke; it is not substituted for the full event windows. The original source hash mismatch guard remains active.','']
    if (out/'fresh_smoke.json').exists():
        smoke=read(out/'fresh_smoke.json')
        lines += [f"The fresh reduced run recorded {smoke['observations']} observations through {smoke['fresh_native_checkpoint']['duration_seconds']} s. Before/after signal colors were {smoke['before_colors']} and {smoke['after_colors']}. Maximum x/y/speed differences from the corresponding saved prefix were {smoke['first_window_max_differences']}. Its full command, seed, metrics and scope are in fresh_smoke.json.",'']
    for key,value in tests.items():lines.append(f'- {key}: {value}')
    lines += ['',
        '## Changes and remaining scope','',
        'Existing implementation commit 68798d7 supplies Stage 2 scene/network adapters, initial-scene ingestion, stand-in handling, background-rule responses, compact selected-trajectory recording and checkpointed run scripts. This continuation adds verified analysis/reporting, input-integrity guards, tests and measured plots. It does not change the frozen planner mathematics or its parameters, overwrite the uploaded ZIP, alter legacy/city planners, or relax acceptance checks.','',
        'Stages 3-6 remain pending. The high-speed static responses and construction traversal are failing reproduction items, not marked solved. Author scenes, coefficients and baseline versions remain unavailable. Only the IEEE paper is available, so all reconstructions and unmatched behaviors remain explicit.','',
        '**Stage 2 checkpoint: stop before Stage 3.**']
    (out/'STAGE2.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def main(args):
    out=args.output;out.mkdir(parents=True,exist_ok=True);conditions=stage2_conditions()
    missing=[c['id'] for c in conditions if not (args.runs/c['id']/'stage2_checkpoint.json').exists()]
    if missing:raise RuntimeError('Incomplete conditions: '+', '.join(missing))
    integrity=verify_evidence(args.runs,conditions)
    (out/'integrity.json').write_text(json.dumps(integrity,indent=2))
    rows=[analyze(args.runs/c['id'],c) for c in conditions]
    if any(r['status']!='MEASURED' for r in rows):
        (out/'measured_results.json').write_text(json.dumps(rows,indent=2));raise RuntimeError('Failed executions recorded; do not publish complete plots')
    a=pd.read_csv(args.runs/'static_80kmh/ego.csv');b=pd.read_csv(args.runs/'static_60kmh/ego.csv')
    paired_data=a[['timestamp','speed']].merge(b[['timestamp','speed']],on='timestamp',suffixes=('_80','_60'),validate='one_to_one')
    if len(paired_data)!=len(a) or len(paired_data)!=len(b):raise ValueError('Static comparison time grids differ')
    paired=float(np.max(np.abs(paired_data.speed_80-paired_data.speed_60)))
    for r in rows:
        if r['id']=='static_80kmh':r['assessment']='consistent no deceleration' if r['no_deceleration'] else 'INCONSISTENT: ego decelerates at 80 km/h'
        if r['id']=='static_60kmh':r['assessment']=('PARTIAL: deceleration but no distinct 60 km/h response' if r['minimum_speed']<r['initial_speed']-1e-6 else 'INCONSISTENT: no moderate deceleration') if paired<=1e-6 else 'distinct speed response observed; moderate is not quantified by paper'
    summary={'seed':1211,'purpose':'qualitative event windows, not completed arrival trials','measured_conditions':len(rows),
        'max_80_60_speed_difference':paired,'signal_events_verified':sum(r.get('event_verified',False) for r in rows if r['id'].startswith(('red_to_green','green_to_red'))),
        'braking_events_verified':sum(r.get('event_verified',False) for r in rows if r['id'].startswith('lead_braking')),
        'lead_conditions_with_advance_lane_change':sum(r.get('ego_advance_lane_changes',0)>0 for r in rows if r['id'].startswith('lead_braking')),
        'conditions_with_collision_events':sum(r['metrics']['collision_events']>0 for r in rows),
        'conditions_with_rule_violations':sum(r['metrics']['rule_violations']>0 for r in rows),
        'measurement_source_sha256':read(args.runs/'conditions.json')['source_sha256'],
        'wall_clock':read(args.runs/'wall_clock.json') if (args.runs/'wall_clock.json').exists() else None,
        'evaluation_command':sys.argv,'verified_inputs':True,
        'analysis_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'strict_successful_arrivals':sum(r['metrics']['compliant_success'] for r in rows),
        'conditions_with_controller_fallback':sum(r['metrics']['controller_intervention_samples']>0 for r in rows),
        'conditions_with_execution_deviation':sum(r['metrics']['execution_deviation_samples']>0 for r in rows),
        'exact_paper_reproduction':False}
    (out/'measured_results.json').write_text(json.dumps(rows,indent=2));(out/'summary.json').write_text(json.dumps(summary,indent=2))
    plots(args.runs,out)
    write_checkpoint(out,args.runs,rows,summary,args)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--runs',type=Path,default=ROOT/'outputs/stage2_20261102/final')
    p.add_argument('--output',type=Path,default=ROOT/'docs/reproduction_20261103/stage2')
    p.add_argument('--report-date',default='2026-11-03')
    p.add_argument('--pytest-xml',type=Path);p.add_argument('--additional-tests-xml',type=Path);p.add_argument('--js-log',type=Path)
    main(p.parse_args())
