"""Stage 4 regression draft; installed in tests at Stage 4 (not auto-collected)."""
from dataclasses import replace
import numpy as np
import pytest
from shapely.geometry import box,LineString
from kars.research.baselines import MatchedPlanner,current_frame
from kars.research.knowledge import Restriction,ResearchKnowledge
from kars.research.sumo import prepare_offline,settings,model_for
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights
from kars.research.dynamics import PointState
from tools.reports.aggregate import summarize,wilson


def test_rs_holds_only_current_phase_and_current_motion():
    now=.5
    current=Restriction('spatial_temporal',box(20,-9,20.1,0),'red',active=(0,1),category='TrafficLightStopArea')
    future=replace(current,source='future-red',active=(1,3))
    car=Restriction('spatial_temporal',box(30,-5,34,-3),'car_occupancy_0',active=(0,1),motion=(2.,0.),acceleration=(-2.,0.))
    view=current_frame([current,future,car],now)
    assert {r.source for r in view}=={'red','car_occupancy_0'}
    assert all(r.active is None and r.acceleration is None for r in view)
    assert next(r for r in view if 'car' in r.source).motion==(1.,0.)


@pytest.mark.parametrize('method',['RS','ASTAR','FRENET'])
def test_baselines_produce_physically_valid_empty_road_plans(tmp_path,method):
    config=settings({'steps':6,'dt':.5,'grid':1.});model=model_for(config);cache=tmp_path/'offline.json';prepare_offline(cache,config)
    planner=ResearchPlanner(cache,model,6,1.,CostWeights(1,1,1),TrajectoryWeights(.1,.3,1),.25,trajectory_solver='osqp')
    plan=MatchedPlanner(planner,method).plan(PointState(20,3,-4.8,0),ResearchKnowledge(),box(5,-8.7,100,-.9),LineString([(0,-4.8),(100,-4.8)]))
    assert plan.feasible,plan.reason
    assert all(model.states.contains(s) for s in plan.trajectory.states)
    assert all(model.inputs.contains(a) for a in plan.trajectory.controls)
    assert all(np.max(abs(b.vector()-model.A@a.vector()-model.B@u))<1e-8 for a,b,u in zip(plan.trajectory.states,plan.trajectory.states[1:],plan.trajectory.controls))


def test_scientific_failures_count_but_censoring_and_worker_errors_do_not():
    r=summarize([{'status':'DONE','metrics':{'compliant_success':1,'collision_free_arrival':1,'average_speed':2}},
                 {'status':'FAILED','metrics':{'compliant_success':0,'collision_free_arrival':0}},
                 {'status':'FAILED','termination':'worker_error'},
                 {'status':'FAILED','error':'per-trial wall timeout'},
                 {'status':'CENSORED','metrics':{'compliant_success':0}},
                 {'status':'BLOCKED'}])
    assert r['n_attempted']==5 and r['n_observed']==2 and r['n_blocked']==1
    assert r['n_censored']==2 and r['n_worker_errors']==1 and r['n_failed']==1
    assert r['strict_success']['rate']==.5 and r['average_speed']['n_valid']==1
    assert wilson(0,0) is None and wilson(0,5)[0]==0


def test_trial_perturbations_are_seeded_and_shared():
    import xml.etree.ElementTree as ET
    from kars.research.trials import initialize_trial
    text='<routes><vType id="car"/><vehicle id="ego" type="car" departSpeed="8"/><vehicle id="other" type="car" departSpeed="4"/></routes>'
    config={'trial_initialization':{'ego_speed_multiplier':.9,'background_seed':10001}}
    a=ET.ElementTree(ET.fromstring(text));b=ET.ElementTree(ET.fromstring(text));initialize_trial(a,config);initialize_trial(b,config)
    assert ET.tostring(a.getroot())==ET.tostring(b.getroot())
    assert float(a.getroot().find("vehicle[@id='ego']").get('departSpeed'))==pytest.approx(7.2)


def test_current_frame_export_does_not_change_native_ego_plans(tmp_path):
    import json,pandas as pd
    from kars.simulation import run_simulation
    cache=tmp_path/'offline.json';overrides={'dt':.2,'steps':4,'grid':1.};prepare_offline(cache,overrides)
    paths=[]
    for mode in ('all','current'):
        path=tmp_path/mode;paths.append(path)
        run_simulation('static','research',seed=82,duration=.8,output=path,make_plots=False,
            config_overrides={'research_cache':str(cache),'research_overrides':{**overrides,'knowledge_export':mode}})
    a,b=[pd.read_csv(p/'ego.csv').drop(columns=['cycle_seconds']) for p in paths]
    pd.testing.assert_frame_equal(a,b,check_exact=True)
    pa,pb=[json.loads((p/'plans.json').read_text()) for p in paths]
    assert [x['trajectory'] for x in pa]==[x['trajectory'] for x in pb]


def test_current_frame_storage_does_not_retain_unqueried_history():
    from types import SimpleNamespace
    from kars.research.sumo import observe_knowledge
    kg=ResearchKnowledge();connection=SimpleNamespace(vehicle=SimpleNamespace(getNextTLS=lambda _:[]))
    for t in range(5):observe_knowledge(kg,connection,[],None,t,{'knowledge_export':'current'},'static')
    assert len([g for g in kg.dataset.graphs() if len(g)])==2
