"""Real SUMO closed-loop execution of the research branch; synthetic scenes.

This adapter never calls the legacy Planner or Python road_constraints.
SUMO supplies tracking and independent safeguards; mismatches are measured,
not described as proof of research-controller fidelity.
"""
from pathlib import Path
from dataclasses import asdict
import hashlib
import importlib.metadata
import json
import math
import platform
import time
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import traci
import yaml
from shapely.geometry import box,LineString,Point
from kars.models import ROOT
from kars.sumo_setup import binary
from kars.scenarios import prepare_routes,prepare_additional,ScenarioWorld
from kars.storage import atomic_json,read_json
from .dynamics import PointMassModel,PointState,InputBounds,StateBounds,RoadFrame
from .reachability import OfflineReachability
from .knowledge import ResearchKnowledge
from .costs import CostWeights
from .trajectory import TrajectoryWeights
from .planner import ResearchPlanner
from .traffic_models import IDMParameters,IDMMOBILController
from .metrics import sample_metrics
from .rdf_io import serialize_trig
from .restrictions import restriction_at


class InitializationError(RuntimeError):
    """Requested initial scene was not admitted; no delayed-window substitution."""
    def __init__(self, evidence):
        self.evidence=evidence
        super().__init__('Ego initialization failed: '+evidence['reason'])


def check_initial_insertion(connection, ego_node, now, output):
    """Fail closed if SUMO queues the requested initial scene past its due tick.

    SUMO reports the completed tick at now, but insertion for that tick is
    attempted at its beginning. An ordinary depart=0 is first observed at dt.
    The native departure time, rather than observation time, detects delay.
    No insertion, car-following or junction safety option is overridden.
    """
    expected=float(ego_node.get('depart','0'))
    if now<=expected+1e-8:return False
    present='ego' in connection.vehicle.getIDList()
    actual=connection.vehicle.getDeparture('ego') if present else None
    evidence={'requested_departure_time':expected,'observation_time':now,
        'actual_departure_time':actual,'requested_position':ego_node.get('departPos'),
        'requested_speed':ego_node.get('departSpeed'),'requested_lane':ego_node.get('departLane'),
        'ego_present':present,'pending_vehicles':list(connection.simulation.getPendingVehicles()),
        'signals':{name:connection.trafficlight.getRedYellowGreenState(name)
                   for name in connection.trafficlight.getIDList()},
        'policy':'strict initial scene; SUMO insertion checks unchanged'}
    if present:
        evidence.update(observed_position=list(connection.vehicle.getPosition('ego')),
            observed_speed=connection.vehicle.getSpeed('ego'),
            observed_lane=connection.vehicle.getLaneID('ego'))
    passed=present and abs(actual-expected)<=1e-8
    evidence['status']='admitted' if passed else 'initialization_error'
    evidence['reason']='requested departure admitted' if passed else (
        'ego queued by SUMO at the requested departure tick' if not present else
        'ego departed later than requested')
    atomic_json(output/'initialization.json',evidence)
    if not passed:
        atomic_json(output/'status.json',{'state':'failed','time':now,
            'end_reason':'initialization_error','error':evidence['reason']})
        raise InitializationError(evidence)
    return True


def settings(overrides=None):
    result=yaml.safe_load((ROOT/'research_config.yaml').read_text())
    result.update(overrides or {})
    # Constructors validate finite intervals and time; grid/horizon validated
    # again when building/loading the required offline artifact.
    PointMassModel(result['dt'],InputBounds(tuple(result['acceleration_lower']),tuple(result['acceleration_upper'])),
                   StateBounds(tuple(result['velocity_lower']),tuple(result['velocity_upper'])))
    if not isinstance(result['steps'],int) or result['steps']<1 or result['grid']<=0:
        raise ValueError('Invalid research horizon/grid')
    if not math.isfinite(result['replan_seconds']) or result['replan_seconds']<=0:
        raise ValueError('Invalid replan period')
    CostWeights(*result['alpha']);TrajectoryWeights(*result['beta'],reading=result.get('trajectory_objective_reading','three_weights'))
    if result.get('background_model') not in ('IDM_MOBIL','SUMO'):raise ValueError('Unknown background model')
    if result.get('research_method','KARS') not in ('KARS','RS','ASTAR','FRENET'):raise ValueError('Unknown research method')
    if result.get('knowledge_export','all') not in ('all','current'):raise ValueError('Unknown knowledge export scope')
    IDMParameters(**result['idm'])
    from .safety import checker_for
    checker_for(result.get('segment_checker','legacy'))
    if not math.isfinite(result.get('inflation_margin',0.)) or result.get('inflation_margin',0.)<0:
        raise ValueError('Inflation margin must be finite and nonnegative')
    if result.get('fallback_behavior','brake') not in ('brake','safe_previous_maneuver'):
        raise ValueError('Unknown fallback behavior')
    if result.get('tracking_policy','actuator_bounds') not in ('legacy','actuator_bounds'):
        raise ValueError('Unknown tracking policy')
    return result


def model_for(config):
    return PointMassModel(config['dt'],InputBounds(tuple(config['acceleration_lower']),tuple(config['acceleration_upper'])),
                         StateBounds(tuple(config['velocity_lower']),tuple(config['velocity_upper'])))


def prepare_offline(path=None,overrides=None):
    config=settings(overrides);model=model_for(config)
    path=Path(path) if path else ROOT/'research_cache/pointmass.json'
    offline=OfflineReachability.build(model,config['steps'],config['grid']);offline.save(path)
    return path


def outcome_flags(arrived,collisions,rule_samples):
    return {'arrived':int(bool(arrived)),'collision_events':int(collisions),
            'success':int(bool(arrived) and collisions==0),
            'collision_free_arrival':int(bool(arrived) and collisions==0),
            'compliant_success':int(bool(arrived) and collisions==0 and rule_samples==0)}


def supported_rule_violation(state,length,width,restrictions,previous=None,previous_restrictions=(),
                             road_bounds=(0,-9.6,1000,0),speed_tolerance=.5):
    footprint=box(state.x-length,state.y-width/2,state.x,state.y+width/2)
    if not box(*road_bounds).covers(footprint):return True
    for original in restrictions:
        r=restriction_at(original,state.time)
        if r.active and not r.active[0]<=state.time<r.active[1]:continue
        if r.prohibited_velocity:
            if r.region.covers(Point(state.x,state.y)) and state.vx>r.prohibited_velocity[0]+speed_tolerance:return True
        elif r.category in ('LaneMarking','construction','accident','RoadBlock','Pedestrian') and footprint.intersects(r.region):return True
    if previous is not None:
        segment=LineString([(previous.x,previous.y),(state.x,state.y)])
        for r in previous_restrictions:
            if r.category=='TrafficLightStopArea' and segment.intersects(r.region):
                if r.active and previous.time<r.active[1] and state.time>=r.active[0] and max(previous.vx,state.vx)>speed_tolerance:return True
    return False


def static_knowledge(config=None):
    kg=ResearchKnowledge()
    config=config or {};root=ET.parse(config.get('network_file',ROOT/'sumo/network/road.net.xml')).getroot()
    for edge in root.findall('edge'):
        if edge.get('id') not in ('in','out'):continue
        for lane in edge.findall('lane'):
            points=[[float(v) for v in p.split(',')[:2]] for p in lane.get('shape').split()]
            width=float(lane.get('width','3.2'));y=points[0][1]
            kg.add_lane_slice(lane.get('id'),box(points[0][0],y-width/2,points[-1][0],y+width/2),width,lane.get('id'))
            # Map-derived boundary witness; unknown paint type is NOT assumed
            # solid and therefore introduces no extra prohibition.
            kg.add_lane_marking(lane.get('id')+'_mapped_boundary',
                LineString([(points[0][0],y-width/2),(points[-1][0],y-width/2)]),
                [lane.get('id')],solid=False,inferred=True)
        lanes=sorted(edge.findall('lane'),key=lambda l:int(l.get('index')))
        for right,left in zip(lanes,lanes[1:]):kg.connect_lanes(right.get('id'),left.get('id'),'hasLeftLane')
    known={lane.get('id') for edge in root.findall('edge') if edge.get('id') in ('in','out') for lane in edge.findall('lane')}
    for link in root.findall('connection'):
        source=link.get('from')+'_'+link.get('fromLane');target=link.get('to')+'_'+link.get('toLane')
        if source in known and target in known:kg.connect_lanes(source,target)
    for junction in root.findall('junction'):
        if junction.get('type')=='traffic_light':
            lanes=[lane for lane in junction.get('incLanes','').split() if lane in known]
            if lanes:kg.add_intersection('intersection_'+junction.get('id'),lanes,junction.get('id'))
    profile=(config or {}).get('experiment',{})
    # A scenario's posted limit must not be shadowed by a lower default rule.
    road_cap=profile['cap_mps'] if profile.get('kind')=='static_speed' else (config or {}).get('road_speed_limit',16.)
    low=config.get('road_ymin',-9.6)-.4
    kg.add_speed_zone('road_limit',box(0,low,1000,1),road_cap)
    if not config.get('paper_scenario'):kg.add_speed_zone('speed_zone',box(650,low,800,1),8.)
    if profile.get('kind') not in ('red_to_green','green_to_red','lead_braking') and not (config.get('paper_scenario') and profile.get('kind')=='construction'):
        cap=profile['cap_mps'] if profile.get('kind')=='static_speed' else 5.
        kg.add_crossing('pedestrian_crossing',box(420,low,450,1),speed_limit=cap,speed_zone_name='crossing_advisory')
        if config.get('paper_scenario') and profile.get('kind')=='static_speed':
            kg.add_speed_zone('crossing_advisory',box(420,low,450,1),cap,
                              source_value=round(cap*3.6),source_unit='km/h')
    if profile.get('kind')=='static_speed':
        kg.add_speed_zone('experimental_speed_zone',box(50,-10,100,1),profile['cap_mps'],
                          source_value=round(profile['cap_mps']*3.6),source_unit='km/h')
    markings=[] if config.get('paper_scenario') and profile.get('kind')!='static_speed' else (
        [(360,480,-6.4)] if config.get('paper_scenario') else [(80,140,-6.4),(80,140,-3.2)])
    for i,(begin,end,y) in enumerate(markings):kg.add_obstacle('solid_marking_'+str(i),box(begin,y-.001,end,y+.001),category='marking',dynamic=False)
    return kg


def observe_knowledge(kg,connection,vehicles,ego,now,config,scenario):
    kg.begin_frame(now);frame=RoadFrame()
    if config.get('knowledge_export','all')=='current':
        # query() joins exactly static + current; archived contexts never enter
        # planning or validation. Bound storage in explicitly compact campaigns.
        keep={kg.static.identifier,kg.dynamic.identifier}
        for context in list(kg.dataset.graphs()):
            if context.identifier not in keep:kg.dataset.remove_graph(context)
    for vehicle in vehicles:
        if vehicle.vehicle_id=='ego':
            kg.add_vehicle('ego',frame.observe(vehicle,now),vehicle.length,vehicle.width,0,config['dt'],ego=True)
            continue
        if vehicle.vehicle_id=='lead' and config.get('lead_intent_broadcast'):
            profile=config.get('experiment',{})
            kg.publish_braking_intent('lead',profile['onset_seconds'],config['idm']['comfortable_braking'],duration=2.,published=now)
        kg.add_vehicle(vehicle.vehicle_id,frame.observe(vehicle,now),vehicle.length,vehicle.width,
                       config['steps'],config['dt'])
    if config.get('native_pedestrians'):
        from .knowledge import K
        from rdflib import Literal
        for name in connection.person.getIDList():
            x,y=connection.person.getPosition(name)
            speed=connection.person.getSpeed(name);angle=math.radians(connection.person.getAngle(name))
            kg.add_obstacle('native_person_'+name,box(x-.3,y-.3,x+.3,y+.3),category='pedestrian')
            subject=K['native_person_'+name]
            for predicate,value in ((K.velocityX,speed*math.sin(angle)),(K.velocityY,speed*math.cos(angle)),(K.referenceTime,now)):
                kg.dynamic.set((subject,predicate,Literal(value)))
    if config.get('paper_construction'):
        for area in config['paper_construction']:
            x,y=area['center'];length,width=area['length'],area['width']
            kg.add_obstacle(area['name']+'_area',box(x-length/2,y-width/2,x+length/2,y+width/2),category='construction')
    elif scenario in ('semi_dynamic','demo','iot_delay'):
        profile=config.get('experiment',{})
        length=profile.get('length',35);width=profile.get('width',3.2)
        kg.add_obstacle('construction',box(315-length,-8-width/2,315,-8+width/2),category='construction')
        if now>=10:kg.add_obstacle('temporary_works',box(390-profile.get('length',30),-4.8-width/2,390,-4.8+width/2),(10,80))
    if config.get('pedestrian_standin'):
        from .stage2 import pedestrian_state
        ped=pedestrian_state(config,now)
        if ped:
            size=ped['size']/2
            kg.add_obstacle('crosswalk_vru_standin',box(ped['x']-size,ped['y']-size,ped['x']+size,ped['y']+size),ped['active'],'pedestrian')
            from .knowledge import K
            from rdflib import Literal
            for prop,value in ((K.velocityX,ped['vx']),(K.velocityY,ped['vy']),(K.referenceTime,now)):
                kg.dynamic.add((K.crosswalk_vru_standin,prop,Literal(value)))
    tls=connection.vehicle.getNextTLS('ego')
    if tls and tls[0][2]>=0:
        name,link,distance,color=tls[0]
        profile=config.get('experiment',{})
        if config.get('paper_scenario') and profile.get('kind') not in ('red_to_green','green_to_red'):
            stop=ego.x+distance-1
            kg.add_signal(name,box(stop,config.get('road_ymin',-9.6)-.4,stop+.1,1),color,
                          [(now,now+config['steps']*config['dt']+1,'G')])
            return
        if profile.get('kind') in ('red_to_green','green_to_red'):
            switch=profile['switch_seconds'];before,after=('r','G') if profile['kind']=='red_to_green' else ('G','r')
            end=now+config['steps']*config['dt']+1
            schedule=[]
            if now<switch:schedule.append((now,min(switch,end),before))
            if switch<end:schedule.append((max(now,switch),end,after))
            stop=ego.x+distance-1
            kg.add_signal(name,box(stop,-10,stop+.1,1),color,schedule)
            return
        logic=next(p for p in connection.trafficlight.getAllProgramLogics(name)
                   if p.programID==connection.trafficlight.getProgram(name))
        phase=connection.trafficlight.getPhase(name);begin=now;end=connection.trafficlight.getNextSwitch(name)
        schedule=[]
        while begin<=now+config['steps']*config['dt']:
            schedule.append((begin,end,logic.phases[phase].state[link]));begin=end
            phase=(phase+1)%len(logic.phases);end=begin+logic.phases[phase].duration
        stop=ego.x+distance-1
        kg.add_signal(name,box(stop,-10,stop+.1,1),color,schedule)


def experiment_signal_state(profile,now,links,main_links=None):
    kind=profile.get('kind')
    controlled_static=profile.get('paper_scenario') and kind in ('static_speed','construction','crosswalk_vru')
    if kind not in ('red_to_green','green_to_red','lead_braking') and not controlled_static:return None
    green=True if kind=='lead_braking' or controlled_static else (now>=profile['switch_seconds']) if kind=='red_to_green' else (now<profile['switch_seconds'])
    # Synthetic controlled main movement; conflicting movements stay red.
    indices=set(main_links if main_links is not None else range(min(2,links)))
    return ''.join('G' if green and i in indices else 'r' for i in range(links))


def install_experiment_signals(connection, profile):
    """Publish the actual schedule before SUMO checks departures at time zero."""
    programs = {}
    for signal in connection.trafficlight.getIDList():
        links = connection.trafficlight.getControlledLinks(signal)
        main = [i for i, movements in enumerate(links)
                if any(a.startswith('in_') and b.startswith('out_') for a,b,_ in movements)]
        initial = experiment_signal_state(profile, 0., len(links), main)
        if initial is None or not main:
            continue
        kind = profile.get('kind')
        switch = float(profile['switch_seconds']) if kind in ('red_to_green','green_to_red') else None
        if switch is not None and (not math.isfinite(switch) or switch <= 0):
            raise ValueError('Signal switch must be finite and positive')
        phases = [traci.trafficlight.Phase(switch if switch is not None else 1e6, initial)]
        if switch is not None:
            phases.append(traci.trafficlight.Phase(1e6, experiment_signal_state(profile,switch,len(links),main)))
        logic = traci.trafficlight.Logic('research_schedule', 0, 0, phases)
        connection.trafficlight.setProgramLogic(signal, logic)
        connection.trafficlight.setProgram(signal, logic.programID)
        connection.trafficlight.setPhase(signal, 0)
        programs[signal] = {'main_links':main, 'states':[p.state for p in phases],
                            'durations':[p.duration for p in phases]}
    return programs


def actuator_tracking_config(config, vehicle_type):
    """Intersect longitudinal planner bounds with the declared ego actuators."""
    effective = dict(config)
    accel = float(vehicle_type.get('accel'))
    decel = float(vehicle_type.get('decel'))
    speed = float(vehicle_type.get('maxSpeed'))
    if not all(math.isfinite(v) and v > 0 for v in (accel,decel,speed)):
        raise ValueError('Ego actuator limits must be finite and positive')
    effective['acceleration_lower'] = [max(config['acceleration_lower'][0],-decel),config['acceleration_lower'][1]]
    effective['acceleration_upper'] = [min(config['acceleration_upper'][0],accel),config['acceleration_upper'][1]]
    effective['velocity_upper'] = [min(config['velocity_upper'][0],speed),config['velocity_upper'][1]]
    model_for(effective)
    return effective


def _snapshot(plan,state,ego,kg,record_graphs=True,road=None):
    low,width,lanes=road or (-9.6,3.2,3)
    lane_of=lambda y:max(0,min(lanes-1,int((y-low)/width)))
    nodes=(list(plan.raw)+[n for n in plan.adjustment.graph if n not in plan.raw]) if record_graphs else list(dict.fromkeys(plan.search.chain if plan.search else []))
    identifier={n:i for i,n in enumerate(nodes)}
    def record(n):
        data=plan.adjustment.graph.nodes[n] if n in plan.adjustment.graph else plan.raw.nodes[n]
        cell=data['cell'];x=cell.longitudinal.centroid;y=cell.lateral.centroid
        return {'id':identifier[n],'x':x.x,'v':x.y,'y':y.x,'vy':y.y,
                'lane':lane_of(y.x),'t':data['time'],'layer':data['layer'],
                'valid':n in plan.adjustment.graph,'reasons':plan.adjustment.rejected.get(n,[]),
                'point_viability':('certified at planning instants' if plan.viability_diagnostics and plan.viability_diagnostics.get('all_states_certified')
                                   else 'existential graph candidate; point continuation not certified')}
    raw=[record(n) for n in nodes];trajectory=None
    if plan.feasible:
        states=plan.trajectory.states
        trajectory={'time':[s.time for s in states],'x':[s.x for s in states],'y':[s.y for s in states],
            'world_y':[s.y for s in states],'velocity':[s.vx for s in states],
            'lane':[lane_of(s.y) for s in states],
            'acceleration':[*plan.trajectory.controls[:,0],plan.trajectory.controls[-1,0]],'optimized':getattr(plan,'method','KARS') not in ('ASTAR','FRENET')}
    return {'time':state.time,'plan_time':state.time,'ego':ego.record(),'raw':raw,
        'continuous_corridor':[{'layer':area.step,'wkt':area.geometry.wkt}
                               for area in plan.corridor.areas] if plan.corridor else [],
        'continuous_motion':{'states':[[s.time,s.x,s.vx,s.y,s.vy] for s in states],
                             'controls':plan.trajectory.controls.tolist()} if trajectory else None,
        'adjusted':[r for r in raw if r['valid']],
        'edges':[(identifier[a],identifier[b]) for a,b in plan.adjustment.graph.edges] if record_graphs else [],
        'chain':[identifier[n] for n in plan.search.chain] if plan.search else [],'trajectory':trajectory,
        'candidates':[],'selected_lane':trajectory['lane'][-1] if trajectory else ego.lane,
        'diagnostics':{'raw_nodes':len(plan.raw),'feasible_nodes':len(plan.adjustment.graph),
                       'solver':getattr(plan,'method','KARS')+': '+str((plan.trajectory.solver_diagnostics or {}).get('solver','no accepted trajectory') if plan.trajectory else 'no accepted trajectory'),'timings_ms':plan.timings_ms},
        'emergency':not plan.feasible,'emergency_reason':plan.reason if not plan.feasible else '',
        'constraints':[{'kind':r.kind,'source':r.source,'shape':r.region.wkt,'category':r.category,'protected':r.protected,
                        'active':r.active,'motion':r.motion,'acceleration':r.acceleration,'reference_time':r.reference_time,
                        'prohibited_velocity':[v if math.isfinite(v) else str(v) for v in r.prohibited_velocity] if r.prohibited_velocity else None} for r in plan.restrictions],
        'triples':len(kg.static)+len(kg.dynamic),'research':{'method':getattr(plan,'method','KARS')+' reconstruction',
        'timings_ms':plan.timings_ms,'reason':plan.reason,'corridor_area':plan.corridor.score if plan.corridor else None,
        'trajectory_objective':plan.trajectory.objective if plan.feasible else None,
        'backward_viability':'graph' if not plan.viability_diagnostics else plan.viability_diagnostics.get('scope','refinement failed; no certificate'),
        'continuous_viability':plan.viability_diagnostics,
        'search_diagnostics':plan.search_diagnostics,
        'solver_diagnostics':plan.trajectory.solver_diagnostics if plan.trajectory else None,
        'offline_required':True,'relaxed_sources':plan.relaxed_sources,
        'infrastructure_relaxation_would_trigger':plan.infrastructure_relaxation_would_trigger},
        'pipeline':{'query_used':True,'query':'\n'.join(kg.queries),'query_rows':[],
                    'rdf_groups':{},'static_triples':len(kg.static),'dynamic_triples':len(kg.dynamic)}}


def run_research(output,legacy_config,seed,duration,gui=False,control_file=None,overrides=None):
    from kars.simulation import collect
    config=settings(overrides);model=model_for(config)
    cache=Path(legacy_config.get('research_cache') or ROOT/'research_cache/pointmass.json')
    OfflineReachability.load(cache,model,config['steps'],config['grid'])
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    net=Path(config.get('network_file',ROOT/'sumo/network/road.net.xml'))
    lanes=config.get('road_lanes',3);lane_width=config.get('lane_width',3.2)
    road_low=config.get('road_ymin',-9.6);road_high=config.get('road_ymax',0.)
    road_center=config.get('road_center_y',-4.8)
    scenario=legacy_config.get('research_scenario','static')
    routes=prepare_routes(output,scenario,legacy_config.get('research_density',9));additional=prepare_additional(output)
    tree=ET.parse(routes);car=tree.getroot().find("vType[@id='car']");car.set('laneChangeModel','SL2015')
    if config.get('background_model')=='IDM_MOBIL':
        car.set('carFollowModel','IDM');car.set('tau',str(config['idm']['time_headway']))
        car.set('minGap',str(config['idm']['minimum_gap']));car.set('accel',str(config['idm']['acceleration']))
        car.set('decel',str(config['idm']['comfortable_braking']))
    profile=config.get('experiment',{})
    if profile.get('kind')=='static_speed':
        car.set('maxSpeed','22.2222222222');tree.getroot().find("vehicle[@id='ego']").set('departSpeed','15')
    if profile.get('kind') in ('red_to_green','green_to_red','lead_braking'):
        tree.getroot().find("vehicle[@id='ego']").set('departPos','440')
        tree.getroot().find("vehicle[@id='ego']").set('departSpeed','10')
        tree.getroot().find("vehicle[@id='lead']").set('departPos','475' if profile['kind']=='lead_braking' else '100')
    if profile.get('kind')=='construction':
        for name in ('work_truck_type','temporary_barrier_type'):
            vtype=tree.getroot().find(f"vType[@id='{name}']")
            if vtype is not None:vtype.set('length',str(profile['length']));vtype.set('width',str(profile['width']))
    ngsim=None
    if config.get('ngsim_scene_dir'):
        from .ngsim import initialize_sumo_routes
        ngsim=initialize_sumo_routes(config['ngsim_scene_dir'],tree,config['idm'],lanes=lanes,lane_width=lane_width,
            ego_target_lane=config.get('ego_target_lane'),longitudinal_offset=config.get('scene_translation_x',0.),
            network_file=net if config.get('paper_scenario') else None)
    if config.get('paper_construction'):
        from .stage2 import add_construction_actors
        add_construction_actors(tree,config['paper_construction'],lanes,lane_width)
    if profile.get('kind')=='lead_braking' and config.get('paper_scenario'):
        ego_node=tree.getroot().find("vehicle[@id='ego']");start=float(ego_node.get('departPos'))
        # Explicit added exogenous actor; other observed traffic retains IDM/MOBIL.
        if tree.getroot().find("vehicle[@id='lead']") is None:
            ET.SubElement(tree.getroot(),'vehicle',id='lead',type=ego_node.get('type'),route='main',depart='0',
                departPos=str(start+35),departLane=ego_node.get('departLane'),departSpeed=ego_node.get('departSpeed'))
    from .trials import initialize_trial
    initialize_trial(tree,config,ngsim)
    if config.get('native_pedestrians'):
        spec=config['native_pedestrians']
        for vehicle in tree.getroot().findall('vehicle'):
            lane=vehicle.get('departLane','')
            if lane.isdigit():vehicle.set('departLane',str(int(lane)+spec.get('vehicle_lane_offset',0)))
        person=ET.SubElement(tree.getroot(),'person',id='native_crossing',depart='0',departPos=str(spec['depart_pos']))
        ET.SubElement(person,'walk',edges=spec.get('edges','cross_in cross_out'),speed=str(spec.get('speed',1.4)))
        departing=[node for node in tree.getroot() if node.tag in ('vehicle','person','flow')]
        for node in departing:tree.getroot().remove(node)
        tree.getroot().extend(sorted(departing,key=lambda node:float(node.get('depart',node.get('begin','0')))))
    if config.get('paper_consistent_actuation',False):
        # Explicit reconstructed actuator alignment, ego only. Safety modes stay
        # unchanged; background IDM/MOBIL types are never altered here.
        from copy import deepcopy
        ego_node=tree.getroot().find("vehicle[@id='ego']")
        original=tree.getroot().find(f"vType[@id='{ego_node.get('type')}']")
        aligned=deepcopy(original);aligned.set('id','paper_ego_actuation')
        aligned.set('maxSpeedLat',str(max(map(abs,model.states.velocity_lower[1:]+model.states.velocity_upper[1:]))))
        aligned.set('lcAccelLat',str(max(abs(model.inputs.lower[1]),abs(model.inputs.upper[1]))))
        aligned.set('latAlignment','center');tree.getroot().insert(0,aligned);ego_node.set('type','paper_ego_actuation')
    requested_config = dict(config)
    if config.get('tracking_policy','actuator_bounds') == 'actuator_bounds':
        ego_node=tree.getroot().find("vehicle[@id='ego']")
        ego_type=tree.getroot().find(f"vType[@id='{ego_node.get('type')}']")
        config=actuator_tracking_config(config,ego_type)
        effective_model=model_for(config)
        if effective_model.inputs != model.inputs:
            key=json.dumps({k:config[k] for k in ('dt','steps','grid','acceleration_lower','acceleration_upper')},sort_keys=True)
            cache=ROOT/'research_cache'/('actuator_'+hashlib.sha256(key.encode()).hexdigest()+'.json')
            if not cache.exists():prepare_offline(cache,config)
        model=effective_model
    planner=ResearchPlanner(cache,model,config['steps'],config['grid'],CostWeights(*config['alpha']),
                            TrajectoryWeights(*config['beta'],reading=config.get('trajectory_objective_reading','three_weights')),config['merge_threshold'],config.get('emergency_relax_infrastructure',False),
                            corridor_revision=config.get('corridor_revision',True),continuous_viability=config.get('continuous_viability',False),
                            trajectory_solver=config.get('trajectory_solver','hybrid'),continuous_viability_mode=config.get('continuous_viability_mode','bounds'),
                            inflation_margin=config.get('inflation_margin',0.),segment_checker=config.get('segment_checker','legacy'))
    if config.get('research_method','KARS')!='KARS':
        from .baselines import MatchedPlanner
        planner=MatchedPlanner(planner,config['research_method'])
    tree.write(routes)
    dt=min(config['dt'],legacy_config['simulation_dt']);label='research_'+str(time.time_ns())
    traci.start([binary('sumo-gui' if gui else 'sumo'),'-c',str(ROOT/'sumo/configs/demo.sumocfg'),'--net-file',str(net),
        '--route-files',str(routes),'--additional-files',str(additional),'--seed',str(seed),
        '--end',str(duration),'--step-length',str(dt),'--lateral-resolution','0.2',
        '--no-step-log','true','--duration-log.disable','true',
        '--tripinfo-output',str(output/'tripinfo.xml'),'--start','--quit-on-end'],label=label)
    con=traci.getConnection(label);kg=static_knowledge(config)
    try:
        signal_programs=install_experiment_signals(con,profile)
    except Exception:
        con.close()
        raise
    oracle=None
    if config.get('infrastructure_channel'):
        from .communication import InfrastructureChannel
        oracle=static_knowledge(config)
        kg=InfrastructureChannel(kg,seed=seed,**config['infrastructure_channel'])
    world=ScenarioWorld('static' if profile.get('kind')=='lead_braking' else scenario,legacy_config,{})
    background=IDMMOBILController(IDMParameters(**config['idm']),**config['mobil'],
        crosswalk_speed=(profile.get('cap_mps',5.) if profile.get('kind')=='static_speed' else
                        5. if not config.get('paper_scenario') or profile.get('kind')=='crosswalk_vru' else None),
        road_cap=profile.get('cap_mps') if config.get('paper_scenario') else None,
        paper_markings=config.get('paper_scenario',False),construction=bool(config.get('paper_construction')),
        lateral_occupancy=config.get('paper_scenario',False),paper_solid_boundary=profile.get('kind')=='static_speed') if config.get('background_model')=='IDM_MOBIL' else None
    if profile.get('kind')=='static_speed':
        for lane in con.lane.getIDList():
            if lane.startswith(('in_','out_')):con.lane.setMaxSpeed(lane,22.2222222222)
    manifest=read_json(output/'manifest.json',{})
    manifest.update(research_config=config,requested_research_config=requested_config,
        tracking_policy=config.get('tracking_policy','actuator_bounds'),signal_programs=signal_programs,
        offline_sha256=hashlib.sha256(cache.read_bytes()).hexdigest(),
        actual_delay=0.,actual_loss=0.,observation_model='perfect TraCI semantic observations',
        background_model='Python IDM/full MOBIL decisions with SUMO SL2015 actuator' if background else 'SUMO defaults',
        reconstruction_parameters=True,synthetic_alternative=True,sumo_version=con.getVersion()[1],
        dependencies={name:importlib.metadata.version(name) for name in ['numpy','scipy','shapely','rdflib','traci']},
        input_hashes={name:hashlib.sha256(p.read_bytes()).hexdigest() for name,p in {
            'offline_cache':cache,'research_config':ROOT/'research_config.yaml','routes':routes,'environment':additional,
            'network':net,'ontology':ROOT/'knowledge_graph/ontology/research.ttl'}.items()})
    if oracle is not None:
        manifest.update(actual_delay=kg.delay,actual_loss=kg.loss,
                        observation_model='delayed V2I signals, work areas and intent; perfect immediate vehicle measurements',
                        compliance_observation_model='independent perfect-observation oracle')
    atomic_json(output/'manifest.json',manifest)
    if ngsim:
        manifest['ngsim']=ngsim;atomic_json(output/'manifest.json',manifest)
    rows=[];traffic=[];plans=[];actuation=[];active=None;last_plan=-math.inf;arrived=False;collisions=0;cancelled=False
    previous_command=None;previous_state=None;previous_restrictions=[];now=0.;snapshot={};initialized=False
    fault_events=[];takeover=False;last_feasible=None;insertion_checked=False
    initial_ego=tree.getroot().find("vehicle[@id='ego']")
    trace=(output/'trace.jsonl').open('w',encoding='utf-8')
    try:
        while now<duration and con.simulation.getMinExpectedNumber()>0:
            command=read_json(Path(control_file),{}) if control_file else {}
            if command.get('action')=='stop':cancelled=True;break
            if command.get('action')=='pause':
                atomic_json(output/'status.json',{'state':'paused','time':now});time.sleep(.1);continue
            begin=time.perf_counter()
            for signal,program in signal_programs.items():
                value=experiment_signal_state(profile,con.simulation.getTime()+dt,len(program['states'][0]),program['main_links'])
                if con.trafficlight.getRedYellowGreenState(signal) != value:
                    con.trafficlight.setPhase(signal,program['states'].index(value))
            con.simulationStep();now=con.simulation.getTime()
            if not insertion_checked:
                insertion_checked=check_initial_insertion(con,initial_ego,now,output)
            collisions+=sum('ego' in (c.collider,c.victim) for c in con.simulation.getCollisions())
            if 'ego' in con.simulation.getArrivedIDList():arrived=True;break
            vehicles=collect(con,now);ego=next((v for v in vehicles if v.vehicle_id=='ego'),None)
            if ego is None:continue
            if config.get('record_actuation') and actuation:
                from .actuation import sample_actuator
                previous=actuation[-1]
                previous.update(response_time=now,observed_next_y=ego.y,observed_next_speed=ego.speed,
                    observed_y_delta=ego.y-previous['observed_y'],remaining_offset=previous['target_y']-ego.y,
                    observed_next_lateral_speed=con.vehicle.getLateralSpeed('ego'))
            if not initialized:
                con.vehicle.setSpeedMode('ego',31);con.vehicle.setLaneChangeMode('ego',512)
                if gui:
                    con.vehicle.setColor('ego',(0,200,255,255))
                    for view in con.gui.getIDList():
                        con.gui.trackVehicle(view,'ego');con.gui.setZoom(view,1200.)
                initialized=True
            world.step(con,now,ego)
            from .stage2 import pedestrian_state
            ped=pedestrian_state(config,now)
            if background:background.step(con,vehicles,now,dt,external_obstacles=[ped] if ped else [])
            if config.get('pedestrian_standin'):
                if ped and 'crosswalk_vru_standin' not in con.poi.getIDList():
                    con.poi.add('crosswalk_vru_standin',ped['x'],ped['y'],(255,140,20,255),poiType='documented pedestrian stand-in')
                elif ped:con.poi.setPosition('crosswalk_vru_standin',ped['x'],ped['y'])
                elif 'crosswalk_vru_standin' in con.poi.getIDList():con.poi.remove('crosswalk_vru_standin')
            if profile.get('kind')=='lead_braking' and now>=profile['onset_seconds'] and 'research_brake' not in world.events:
                if 'lead' in con.vehicle.getIDList():
                    con.vehicle.slowDown('lead',0.,2.);world.events['research_brake']=now
                    world.log(now,'braking','Synthetic condition lead braking',onset=profile['onset_seconds'])
            t=time.perf_counter();observe_knowledge(kg,con,vehicles,ego,now,config,scenario);rdf_ms=(time.perf_counter()-t)*1000
            if oracle is not None:
                kg.finalize_frame()
                observe_knowledge(oracle,con,vehicles,ego,now,config,scenario)
            state=PointState(ego.x,ego.speed,ego.y,con.vehicle.getLateralSpeed('ego'),now)
            planned=now-last_plan>=config['replan_seconds']-1e-8
            semantic=None
            if planned:
                # Keep the planner's query timing and reuse that same immutable
                # frame for compliance. The next observation builds a new frame.
                from types import SimpleNamespace
                def frame_restrictions():
                    nonlocal semantic
                    if semantic is None:
                        semantic=kg.restrictions()
                    return semantic
                active=planner.plan(state,SimpleNamespace(restrictions=frame_restrictions),box(ego.length,road_low+ego.width/2,1000,road_high-ego.width/2),
                    LineString([(-100,road_center),(1100,road_center)]),ego.length,ego.width)
                last_plan=now;snapshot=_snapshot(active,state,ego,kg,config.get('record_reachable_graphs',True),(road_low,lane_width,lanes))
                from collections import Counter
                snapshot['research']['rejected_by_source']=dict(Counter(reason for reasons in active.adjustment.rejected.values() for reason in reasons))
                snapshot['research']['graph_recording']='full' if config.get('record_reachable_graphs',True) else 'selected_chain_only'
                snapshot['research']['rdf_generation_ms']=rdf_ms;plans.append(snapshot)
                from .knowledge import K,RDF
                snapshot['research']['braking_intent_count']=len(list(kg.dynamic.subjects(RDF.type,K.BrakingIntent)))
            fallback=active is None or not active.feasible
            fallback_source='safe_stop_request'
            if fallback:
                target_speed=max(0.,ego.speed-abs(model.inputs.lower[0])*dt);offset=0.
                if config.get('fallback_behavior','brake')=='safe_previous_maneuver' and last_feasible is not None:
                    from .planner import configuration_space
                    from .safety import conservative_segment_valid
                    prior=last_feasible.trajectory
                    index=int(round((now-prior.states[0].time)/model.dt))
                    if 0<=index<len(prior.controls):
                        if semantic is None:semantic=kg.restrictions()
                        rules=[configuration_space(r,ego.length,ego.width,config.get('inflation_margin',0.)) for r in semantic]
                        control=prior.controls[index]
                        try:candidate=model.step(state,control)
                        except ValueError:candidate=None
                        allowed=box(ego.length,road_low+ego.width/2,1000,road_high-ego.width/2)
                        if candidate is not None and model.states.contains(candidate) and conservative_segment_valid(state,control,dt,rules,allowed):
                            target_speed=candidate.vx;offset=candidate.y-state.y
                            fallback_source='validated_previous_maneuver'
            else:
                last_feasible=active
                index=min(len(active.trajectory.states)-1,max(1,round((now-last_plan+dt)/model.dt)))
                target=active.trajectory.states[index]
                target_speed=target.vx;offset=target.y-ego.y
            if fallback and not takeover:
                fault_events.append({'time':now,'event':'takeover_requested','reconstruction':True,
                                     'reason':active.reason if active else 'no active plan',
                                     'response':fallback_source})
                takeover=True
            elif not fallback and takeover:
                fault_events.append({'time':now,'event':'planning_resumed','reconstruction':True})
                takeover=False
            if config.get('record_actuation'):
                from .actuation import sample_actuator
                entry={'time':now,'observed_y':ego.y,'observed_speed':ego.speed,
                    'target_y':ego.y+offset,'requested_offset':offset,'command_speed':target_speed,
                    'command_issued':ego.road_id in ('in','out'),
                    'deadband_suppressed':False,'edge_suppressed':ego.road_id not in ('in','out'),
                    'fallback':fallback,'horizon_y':active.trajectory.states[-1].y if active and active.feasible else None,
                    'before':sample_actuator(con)}
            con.vehicle.setSpeed('ego',float(target_speed))
            if ego.road_id in ('in','out'):con.vehicle.changeSublane('ego',float(offset))
            if config.get('record_actuation'):
                entry['after']=sample_actuator(con);actuation.append(entry)
            if semantic is None:semantic=kg.restrictions()
            compliance=oracle.restrictions() if oracle is not None else semantic
            violation=supported_rule_violation(state,ego.length,ego.width,compliance,previous_state,previous_restrictions,
                (0,road_low,1000,road_high),config.get('rule_speed_tolerance',.5))
            previous_state=state;previous_restrictions=compliance
            footprint=box(ego.x-ego.length,ego.y-ego.width/2,ego.x,ego.y+ego.width/2)
            clearance=min((footprint.distance(box(v.x-v.length,v.y-v.width/2,v.x,v.y+v.width/2))
                           for v in vehicles if v.vehicle_id!='ego'),default=None)
            rows.append({**ego.record(),'distance':con.vehicle.getDistance('ego'),'rule_violation':int(violation),
                'clearance':clearance,
                'planner_feasible':int(not fallback),'controller_fallback':int(fallback),'planned':int(planned),
                'takeover_requested':takeover,'fallback_response':fallback_source if fallback else '',
                'native_person_count':len(con.person.getIDList()) if config.get('native_pedestrians') else 0,
                'command_speed':target_speed,'command_lateral_offset':offset,
                'pedestrian_active':int(ped is not None),'pedestrian_x':ped['x'] if ped else None,
                'pedestrian_y':ped['y'] if ped else None,
                'execution_deviation':int(previous_command is not None and abs(ego.speed-previous_command)>.5),
                'cycle_seconds':time.perf_counter()-begin})
            previous_command=target_speed;traffic.extend(v.record() for v in vehicles)
            # Store full scientific cells/edges once per plan in plans.json;
            # browser payload sampling never changes reachability or search.
            sample=snapshot['raw'][::max(1,math.ceil(len(snapshot['raw'])/2000))]
            selected_ids=set(snapshot['chain']);sample_ids={r['id'] for r in sample}
            sample=sample+[r for r in snapshot['raw'] if r['id'] in selected_ids-sample_ids]
            ids={r['id'] for r in sample}
            live={**snapshot,'raw':sample,'adjusted':[r for r in sample if r['valid']],
                  'edges':[(a,b) for a,b in snapshot['edges'] if a in ids and b in ids],
                  'display_sampled':True,'time':now,'ego':ego.record(),'vehicles':[v.record() for v in vehicles],
                  'age':0.,'signals':[],'history':[],'sensing':{'range':legacy_config['sensor_range']},
                  'planning_ms':sum(active.timings_ms.values()) if active else 0.,
                  'query_ms':active.timings_ms.get('knowledge',0.) if active else 0.}
            atomic_json(output/'live.json',live)
            trace.write(json.dumps({k:live[k] for k in ['time','ego','vehicles','age','signals','sensing','planning_ms','query_ms']})+'\n');trace.flush()
            atomic_json(output/'status.json',{'state':'running','time':now})
            realtime=float(command.get('realtime_factor',legacy_config.get('realtime_factor',0)))
            if realtime>0:time.sleep(max(0,dt/realtime-(time.perf_counter()-begin)))
    finally:
        trace.close();con.close()
    data=pd.DataFrame(rows)
    if data.empty:raise RuntimeError('Research run produced no ego samples')
    data.to_csv(output/'ego.csv',index=False);pd.DataFrame(traffic).to_csv(output/'traffic.csv',index=False)
    if config.get('record_actuation'):atomic_json(output/'actuation.json',actuation)
    atomic_json(output/'plans.json',plans)
    atomic_json(output/'fault_events.json',fault_events)
    if oracle is not None:atomic_json(output/'communication_events.json',kg.events)
    if config.get('knowledge_export','all')=='current':
        # Storage-only scope: all operational queries above still ran unchanged.
        # Retain static and final frame; per-plan restrictions are in plans.json.
        from rdflib import Dataset
        exported=Dataset()
        for graph in (kg.static,kg.dynamic):
            for triple in graph:exported.graph(graph.identifier).add(triple)
        serialize_trig(exported,output/'knowledge.trig')
    else:serialize_trig(kg.dataset,output/'knowledge.trig')
    manifest['knowledge_export_scope']=config.get('knowledge_export','all')
    atomic_json(output/'manifest.json',manifest)
    from .ontology_validation import validate_instances
    atomic_json(output/'ontology_instances.json',validate_instances(kg))
    atomic_json(output/'timeline.json',world.timeline)
    if background:pd.DataFrame(background.records).to_csv(output/'background_commands.csv',index=False)
    metrics={'scenario':scenario,'algorithm':'research','seed':seed,'arrived':int(arrived),'collision_events':collisions,
        'success':int(arrived and collisions==0),'compliant_success':int(arrived and collisions==0 and data.rule_violation.sum()==0),
        'rule_violations':int(data.rule_violation.sum()),'planner_feasible_fraction':float(data.planner_feasible.mean()),
        'controller_intervention_samples':int(data.controller_fallback.sum()),'execution_deviation_samples':int(data.execution_deviation.sum()),
        **sample_metrics(data.speed.to_numpy(),data.acceleration.to_numpy(),data.timestamp.to_numpy()),'final_time':now,
        'end_reason':'cancelled' if cancelled else 'arrived' if arrived else 'duration_limit' if now>=duration-1e-8 else 'demand_exhausted',
        'synthetic_alternative':True,'exact_paper_reproduction':False,'sumo_safety_enabled':True,
        'compliance_scope':'speed caps, scheduled stop regions, straight-road boundary, solid markings, construction; not all traffic laws'}
    metrics['background_model_commands']=len(background.records) if background else 0
    metrics['minimum_clearance']=float(data.clearance.min()) if data.clearance.notna().any() else None
    metrics['planning_time_ms']=[sum(p['research']['timings_ms'].values()) for p in plans]
    metrics['controller_fallback_count']=sum(p['emergency'] for p in plans)
    metrics['sumo_intervention_count']=None
    metrics['sumo_intervention_proxy_count']=int(data.execution_deviation.sum())
    metrics['sumo_intervention_measurement']='Tracking-deviation proxy only; SUMO does not expose an authoritative intervention counter'
    metrics['ngsim_derived']=ngsim is not None
    metrics['infrastructure_relaxation_would_trigger_count']=sum(
        bool(p['research'].get('infrastructure_relaxation_would_trigger',False)) for p in plans)
    metrics.update(outcome_flags(arrived,collisions,int(data.rule_violation.sum())))
    atomic_json(output/'metrics.json',metrics)
    return metrics
