"""Deterministic condition manifests; missing paper data are never fabricated."""
from pathlib import Path
import json
import math
import xml.etree.ElementTree as ET
from kars.models import ROOT
from kars.simulation import run_simulation
from .sumo import prepare_offline,settings
from .metrics import aggregate_runs


def condition_manifest(trials=15):
    if not isinstance(trials,int) or trials<1:raise ValueError('Positive trial count required')
    rows=[]
    def add(name,scenario,steps,profile,seed=1,status='SYNTHETIC_ALTERNATIVE',blocker=None):
        rows.append({'id':name,'scenario':scenario,'steps':steps,'seed':seed,'experiment':profile,
                     'status':status,'blocker':blocker,'exact_paper_reproduction':False})
    for speed in [80,60,30]:add(f'static_{speed}kmh','static',30,{'kind':'static_speed','cap_mps':speed/3.6})
    for size,length,width in [('small',6,3),('medium',8,4.5),('large',None,None)]:
        for seed in range(1,trials+1):
            add(f'construction_{size}_{seed}','semi_dynamic',30,{'kind':'construction','size':size,'length':length,'width':width},seed,
                'BLOCKED' if size=='large' else 'SYNTHETIC_ALTERNATIVE',
                'Table I repeats small/large dimensions; original geometry clarification required' if size=='large' else None)
    for kind,delays in [('red_to_green',range(1,7)),('green_to_red',range(1,5))]:
        for delay in delays:add(f'{kind}_{delay}s','dynamic',60,{'kind':kind,'switch_seconds':delay})
    for delay in range(1,5):add(f'lead_braking_{delay}s','dynamic',60,{'kind':'lead_braking','onset_seconds':delay})
    for baseline in ['Frenetix','paper_A_star','Klischat_Althoff_RS']:
        blocker=('Public Frenetix source found; compatible runtime, paper version and scenario adapter not validated'
                 if baseline=='Frenetix' else 'Independent paper-version implementation and scenario adapter not supplied')
        add('baseline_'+baseline,'dynamic',60,{},status='BLOCKED',blocker=blocker)
    return {'schema':1,'paper':'10.1109/JIOT.2025.3613790','dataset':'synthetic SUMO alternative; not NGSIM',
            'author_parameters_recovered':False,'conditions':rows}


def condition_duration(condition):
    """Traversal at declared initial speed, 50% travel margin + 30 s stops.

    This fixed budget is an experimental timeout, never a success definition.
    Permanently blocked/red scenarios may still fail honestly at that timeout.
    """
    profile=condition['experiment'];kind=profile.get('kind')
    routes=ET.parse(ROOT/'sumo/routes/traffic.rou.xml').getroot()
    ego=routes.find("vehicle[@id='ego']")
    network=ET.parse(ROOT/'sumo/network/road.net.xml').getroot()
    edges=routes.find("route[@id='main']").get('edges').split()
    length=sum(float(network.find(f"edge[@id='{edge}']/lane").get('length')) for edge in edges)
    start=float(ego.get('departPos'));speed=float(ego.get('departSpeed'))
    if kind=='static_speed':speed=15.
    if kind in ('red_to_green','green_to_red','lead_braking'):start,speed=440.,10.
    return math.ceil(max(0.,length-start)/speed*1.5+30.)


def run_manifest(folder,ids=None,duration=None,trials=15):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);manifest=condition_manifest(trials)
    (folder/'conditions.json').write_text(json.dumps(manifest,indent=2))
    requested=set(ids or []);known={row['id'] for row in manifest['conditions']}
    if requested-known:raise ValueError('Unknown condition IDs: '+str(sorted(requested-known)))
    results=[]
    for condition in manifest['conditions']:
        if requested and condition['id'] not in requested:continue
        if condition['status']=='BLOCKED':
            results.append({'id':condition['id'],'status':'BLOCKED','reason':condition['blocker']});continue
        budget=float(duration) if duration is not None else condition_duration(condition)
        if not math.isfinite(budget) or budget<=0:raise ValueError('Positive finite duration required')
        condition['duration_seconds']=budget
        condition['duration_policy']='explicit override' if duration is not None else 'route traversal at initial speed * 1.5 + 30 seconds'
        overrides={'steps':condition['steps'],'experiment':condition['experiment'],'emergency_relax_infrastructure':False}
        (folder/'conditions.json').write_text(json.dumps(manifest,indent=2))
        cache=folder/f'offline_{condition["steps"]}.json'
        if not cache.exists():prepare_offline(cache,overrides)
        metrics=run_simulation(condition['scenario'],'research',condition['seed'],budget,output=folder/condition['id'],
            make_plots=False,config_overrides={'research_cache':str(cache),'research_overrides':overrides})
        results.append({'id':condition['id'],'status':'MEASURED_SYNTHETIC','duration_seconds':budget,'metrics':metrics})
        (folder/'results.json').write_text(json.dumps(results,indent=2))
    (folder/'results.json').write_text(json.dumps(results,indent=2))
    (folder/'aggregate.json').write_text(json.dumps(aggregate_runs(results),indent=2))
    return results
