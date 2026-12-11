"""Timing, insertion, tracking and resource regressions for recovery Step3."""
import json
import math
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import networkx as nx
import pytest
from shapely.geometry import Point, box, LineString

from kars.research.baselines import geometric_astar, MatchedPlanner
from kars.research.dynamics import PointMassModel, PointState
from kars.research.sumo import (settings, model_for, prepare_offline, actuator_tracking_config,
                                install_experiment_signals)
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights, segment_valid
from kars.research.knowledge import ResearchKnowledge, Restriction


def small_graph(disjoint=False):
    graph=nx.DiGraph(); graph.graph.update(root=0,horizon=1)
    graph.add_node(0,cell=SimpleNamespace(longitudinal=Point(0,1),lateral=Point(0,0)))
    region=box(100,100,101,101) if disjoint else box(-2,-2,2,2)
    graph.add_node(1,cell=SimpleNamespace(longitudinal=region,lateral=region))
    graph.add_edge(0,1,weight=1.)
    return graph


@pytest.mark.parametrize('seconds,labels,disjoint,expected',[
    (0,50000,False,'time_budget_exhausted'),
    (20,0,False,'label_budget_exhausted'),
    (20,50000,True,'exhausted'),
    (20,50000,False,'found'),
])
def test_astar_reports_distinct_terminations(seconds,labels,disjoint,expected):
    details={}
    geometric_astar(small_graph(disjoint),1,PointMassModel(),details,max_seconds=seconds,max_labels=labels)
    assert details['termination']==expected
    assert details['elapsed_seconds']>=0


def test_astar_failed_search_keeps_stage_time(tmp_path,monkeypatch):
    from kars.research import baselines
    config=settings({'steps':2,'dt':.5});model=model_for(config)
    cache=prepare_offline(tmp_path/'cache.json',config)
    base=ResearchPlanner(cache,model,2,1.,CostWeights(1,1,1),TrajectoryWeights(.1,.3,1),.25)
    def stopped(graph,target,model,diagnostics):
        diagnostics['termination']='time_budget_exhausted'
        return []
    monkeypatch.setattr(baselines,'geometric_astar',stopped)
    result=MatchedPlanner(base,'ASTAR').plan(PointState(20,3,-4.8,0),ResearchKnowledge(),
                 box(5,-8.7,100,-.9),LineString([(0,-4.8),(100,-4.8)]))
    assert result.timings_ms['search_and_lp']>0
    assert result.search_diagnostics['termination']=='time_budget_exhausted'
    assert 'time_budget_exhausted' in result.reason


def test_actuator_contract_only_tightens_actual_limits():
    config=settings()
    result=actuator_tracking_config(config,ET.fromstring('<vType accel="1.5" decel="2" maxSpeed="16"/>'))
    assert result['acceleration_lower']==[-2.,-2.]
    assert result['acceleration_upper']==[1.5,2.]
    assert result['velocity_upper']==[16.,3.]
    assert config['acceleration_lower']==[-4.,-2.]
    assert result['alpha']==config['alpha'] and result['beta']==config['beta']


def test_signal_program_publishes_future_green_before_insertion():
    calls=[]
    tls=SimpleNamespace(getIDList=lambda:['center'],
        getControlledLinks=lambda _: [(('in_1','out_1',':via'),),(('cross_in_0','cross_out_0',':cross'),)],
        setProgramLogic=lambda name,logic:calls.append(logic),setProgram=lambda *a:None,setPhase=lambda *a:None)
    programs=install_experiment_signals(SimpleNamespace(trafficlight=tls),{'kind':'red_to_green','switch_seconds':5})
    assert [phase.state for phase in calls[0].phases]==['rr','Gr']
    assert calls[0].phases[0].duration==5
    assert programs['center']['main_links']==[0]


@pytest.mark.parametrize('distance',[20.,40.])
def test_native_red_start_preserves_admission_safety_and_initial_scene(tmp_path,distance):
    from kars.simulation import run_simulation
    config={'steps':6,'dt':.1,'grid':1.,'paper_scenario':True,
            'experiment':{'kind':'red_to_green','switch_seconds':5,'paper_scenario':True},
            'synthetic_ego':{'x':496.-distance,'speed':6.5370456,'length':5.,'width':1.8,'lane':1}}
    cache=prepare_offline(tmp_path/'cache.json',config)
    def run():
        return run_simulation('dynamic','research',seed=13000,duration=.3,output=tmp_path/'run',make_plots=False,
           config_overrides={'research_cache':str(cache),'research_overrides':config})
    if distance==20.:
        from kars.research.sumo import InitializationError
        with pytest.raises(InitializationError,match='queued by SUMO'):
            run()
        evidence=json.loads((tmp_path/'run/initialization.json').read_text())
        assert evidence['status']=='initialization_error' and evidence['observation_time']==pytest.approx(.1)
        assert evidence['requested_position']=='476.0' and evidence['requested_speed']=='6.5370456'
        assert 'ego' in evidence['pending_vehicles'] and not evidence['ego_present']
        assert not (tmp_path/'run/metrics.json').exists()
        return
    result=run()
    evidence=json.loads((tmp_path/'run/initialization.json').read_text())
    assert evidence['status']=='admitted' and evidence['actual_departure_time']==0.
    assert evidence['observed_speed']==pytest.approx(6.5370456)
    assert result['final_time']==pytest.approx(.3)
    assert result['sumo_safety_enabled']
    manifest=json.loads((tmp_path/'run/manifest.json').read_text())
    assert manifest['signal_programs']['center']['states'][1].count('G')>0
    plans=json.loads((tmp_path/'run/plans.json').read_text())
    assert plans[0]['continuous_motion']['states'][0][2]==plans[0]['ego']['speed']


@pytest.mark.parametrize('time_start,time_end',[(.5,.500000015),(.5,.500000001)])
def test_nominal_speed_boundary_uses_the_same_cap_as_event_partition(time_start,time_end):
    rule=Restriction('spatial_temporal_speed',box(-1,-1,1,1),'boundary',(.5,math.inf),(time_start,time_end))
    assert not segment_valid(PointState(0,0,0,0),(1,0),1,[rule])
    assert segment_valid(PointState(0,.5,0,0),(0,0),1,[rule])


def test_worker_launch_error_is_saved_after_ram_recovers(tmp_path,monkeypatch):
    from tools.campaigns import benchmark
    readings=iter([.81,.7])
    monkeypatch.setattr(benchmark,'trial_folder',lambda spec:tmp_path)
    monkeypatch.setattr(benchmark,'system_memory_fraction',lambda:next(readings))
    monkeypatch.setattr(benchmark.time,'sleep',lambda _:None)
    def failed_launch(*a,**k):raise OSError('fixture launch failure')
    monkeypatch.setattr(benchmark.subprocess,'Popen',failed_launch)
    row=benchmark.run_worker({'duration':1},1)
    assert row['termination']=='worker_error' and row['error_type']=='OSError'
    assert json.loads((tmp_path/'checkpoint.json').read_text())['error']=='fixture launch failure'
    assert row['commit'] is None and 'commit' in row['provenance_errors']


@pytest.mark.parametrize('memory,timeout,expected',[(.9,1,'memory_limit'),(.5,1e-9,'wall_timeout')])
def test_running_worker_stop_cause_is_preserved(tmp_path,monkeypatch,memory,timeout,expected):
    from tools.campaigns import benchmark
    readings=iter([.5,memory])
    class Worker:
        returncode=None
        pid=99999999
        def poll(self):return self.returncode
    worker=Worker()
    monkeypatch.setattr(benchmark,'commit',lambda:'fixture')
    monkeypatch.setattr(benchmark,'hashes',lambda:{})
    monkeypatch.setattr(benchmark,'trial_folder',lambda spec:tmp_path)
    monkeypatch.setattr(benchmark,'system_memory_fraction',lambda:next(readings))
    monkeypatch.setattr(benchmark.subprocess,'Popen',lambda *a,**k:worker)
    monkeypatch.setattr(benchmark,'_terminate_worker',lambda p:setattr(p,'returncode',-9))
    row=benchmark.run_worker({'duration':1},timeout,memory_wait_seconds=0)
    assert row['status']=='CENSORED' and row['termination']==expected
    assert row['arrived'] is None
    assert json.loads((tmp_path/'status.json').read_text())['end_reason']==expected


def test_worker_limit_rejects_oversubscription_before_launch():
    from tools.campaigns import benchmark
    with pytest.raises(ValueError,match='Workers'):
        benchmark.main(SimpleNamespace(workers=11))


def test_campaign_preserves_initialization_failure_separately(tmp_path,monkeypatch):
    from tools.campaigns import native
    from kars.research.sumo import InitializationError
    monkeypatch.setattr(native,'ROOT',tmp_path)
    monkeypatch.setattr(native,'trial_folder',lambda spec:tmp_path/'trial')
    monkeypatch.setattr(native,'commit',lambda:'fixture')
    monkeypatch.setattr(native,'hashes',lambda:{})
    stage=tmp_path/'docs/reproduction_20261103/fixture';stage.mkdir(parents=True)
    (stage/'offline_6.json').write_text('{}')
    evidence={'reason':'ego queued by SUMO at the requested departure tick','observation_time':.1}
    def rejected(*args,**kwargs):raise InitializationError(evidence)
    monkeypatch.setattr(native,'run_simulation',rejected)
    row=native.execute({'stage':'fixture','overrides':{'steps':6},'duration':6,'seed':13000})
    assert row['status']=='FAILED' and row['termination']=='initialization_error'
    assert row['initialization']==evidence and row['arrived'] is None
    assert not (tmp_path/'trial/metrics.json').exists()


def test_late_departure_is_not_substituted_for_the_requested_scene(tmp_path):
    from kars.research.sumo import check_initial_insertion,InitializationError
    con=SimpleNamespace(vehicle=SimpleNamespace(getIDList=lambda:['ego'],getDeparture=lambda _:4.9,
        getPosition=lambda _:(476.,-4.8),getSpeed=lambda _:6.5370456,getLaneID=lambda _:'in_1'),
        simulation=SimpleNamespace(getPendingVehicles=lambda:[]),
        trafficlight=SimpleNamespace(getIDList=lambda:['center'],getRedYellowGreenState=lambda _:'rrGGGr'))
    with pytest.raises(InitializationError,match='later than requested'):
        check_initial_insertion(con,ET.fromstring('<vehicle depart="0" departPos="476" departSpeed="6.5370456"/>'),5.,tmp_path)
    assert json.loads((tmp_path/'initialization.json').read_text())['actual_departure_time']==4.9
