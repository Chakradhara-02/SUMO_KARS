import itertools
import numpy as np
import pytest
from rdflib import RDF,Literal,XSD
from shapely.geometry import box,Point,LineString
from kars.research.knowledge import ResearchKnowledge,K
from kars.research.ontology_validation import validate_instances
from kars.research.dynamics import PointState,PointMassModel
from kars.research.reachability import input_effect,OfflineReachability
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights,position_objective,optimize_trajectory
from kars.research.planner import ResearchPlanner
from kars.research.metrics import sample_metrics,success_rate,aggregate_runs


def complete_scene():
    kg=ResearchKnowledge()
    kg.add_lane_slice('a',box(0,-2,20,0),2,'lane_a');kg.add_lane_slice('b',box(0,0,20,2),2,'lane_b')
    kg.connect_lanes('lane_a','lane_b','hasLeftLane')
    kg.add_lane_marking('middle',LineString([(0,0),(20,0)]),['a','b'])
    kg.add_walkway('walk_a',box(0,-4,20,-2),'lane_a');kg.add_walkway('walk_b',box(0,2,20,4),'lane_b')
    kg.add_crossing('crossing',box(8,-2,9,2),['walk_a','walk_b'],speed_limit=5)
    kg.add_intersection('junction',['lane_a','lane_b'],'light')
    kg.add_signal('light',box(10,-2,10.1,2),'r',[(0,2,'r'),(2,4,'G')])
    kg.add_stop_area('stop',box(3,-2,3.1,2));kg.add_stop_area('yield',box(5,-2,5.1,2),'YieldStopArea')
    kg.add_obstacle('works',box(30,-2,35,2));kg.add_obstacle('accident',box(40,-2,45,2),category='accident')
    kg.add_vehicle('ego',PointState(0,4,-1,0),5,1.8,0,.2,ego=True)
    kg.add_vehicle('car',PointState(50,4,-1,0),5,1.8,6,.2)
    return kg


def test_all_ten_ontology_equations_have_explicit_valid_scene_witnesses():
    report=validate_instances(complete_scene())
    assert report['valid'],report['issues']
    assert all(count>0 for count in report['instance_counts_by_equation'].values())


def test_ontology_diagnostics_find_missing_vehicle_facts_enum_and_integer_violations():
    kg=complete_scene();kg.dynamic.remove((K.ego,K.hasSpeed,None))
    kg.dynamic.set((K.works,K.hasType,Literal('construction')))
    kg.static.set((K.crossing_limit,K.hasSpeedLimitValue,Literal(1.5)))
    assert {1,9,10}<={r['equation'] for r in validate_instances(kg)['issues']}


def test_crossing_upper_cardinality_is_two_not_exactly_two():
    kg=complete_scene()
    kg.add_crossing('empty_endpoints',box(0,-2,1,2))
    assert validate_instances(kg)['valid']
    kg.add_walkway('third',box(0,4,20,5),'lane_b')
    with pytest.raises(ValueError,match='at most two'):kg.add_crossing('bad',box(1,-2,2,2),['walk_a','walk_b','third'])
    with pytest.raises(ValueError,match='at most two'):kg.add_crossing('crossing',box(8,-2,9,2),['third'])
    kg.static.add((K.crossing,K.connectsWalkways,K.third))
    assert any(r['equation']==6 for r in validate_instances(kg)['issues'])


def test_integer_source_speed_unit_preserves_si_cap_without_rounding():
    kg=ResearchKnowledge();kg.add_lane_slice('lane',box(0,-2,30,2),4)
    kg.add_speed_zone('source',box(0,-3,30,3),80/3.6,source_value=80,source_unit='km/h')
    assert kg.static.value(K.source,K.hasSpeedLimitValue).datatype==XSD.integer
    assert kg.restrictions()[0].prohibited_velocity[0]==pytest.approx(80/3.6)
    kg.static.set((K.source,K.hasSpeedLimitValue,Literal(30,datatype=XSD.integer)))
    assert kg.restrictions()[0].prohibited_velocity[0]==pytest.approx(30/3.6)
    # Unknown source units are not invented to satisfy an integer axiom.
    kg.add_speed_zone('fraction',box(0,-3,30,3),2.125)
    assert any(r['equation']==10 and r['subject']==str(K.fraction) for r in validate_instances(kg)['issues'])


@pytest.mark.parametrize('kind',['StopSignArea','YieldStopArea'])
def test_stop_subclasses_are_operational_and_explicit_clearance_releases_them(tmp_path,kind):
    model=PointMassModel(.2);cache=tmp_path/'rs.json';OfflineReachability.build(model,6,.25).save(cache)
    planner=ResearchPlanner(cache,model,6,.25,CostWeights(1,1,1),TrajectoryWeights(1,1,1),.25)
    kg=ResearchKnowledge();kg.add_lane_slice('lane',box(-1,-3,30,3),6)
    kg.add_stop_area('sign',box(1,-3,2,3),kind)
    args=(PointState(0,4,0,0),kg,box(-5,-2,30,2),LineString([(-5,0),(30,0)]))
    blocked=planner.plan(*args,length=0,width=0)
    assert not blocked.feasible and any(r.category==kind for r in blocked.restrictions)
    kg.dynamic.set((K.sign,K.hasEgoClearance,Literal(True)))
    assert planner.plan(*args,length=0,width=0).feasible


def test_walkway_is_operational_and_unknown_map_markings_are_not_solid_obstacles():
    kg=complete_scene();rs=kg.restrictions()
    assert sum(r.category=='Walkway' for r in rs)==2
    assert not any(r.source==str(K.middle) for r in rs)
    kg.static.set((K.middle,K.prohibitsCrossing,Literal(True)))
    assert any(r.source==str(K.middle) for r in kg.restrictions())


def test_vehicle_occupancies_do_not_masquerade_as_incomplete_vehicle_instances():
    kg=complete_scene();assert len(list(kg.dynamic.subjects(RDF.type,K.Vehicle)))==2
    assert len(list(kg.dynamic.subjects(RDF.type,K.VehicleOccupancy)))==7
    assert not any(r['equation']==1 for r in validate_instances(kg)['issues'])
    graph=kg.static+kg.dynamic
    for relation in [K.locatedAt,K.hasSpeed,K.hasType,K.hasCurrentColor,K.hasFutureColor]:
        assert not any(isinstance(v,Literal) for v in graph.objects(None,relation))


def test_nominal_roadblock_type_controls_category_and_stop_clearance_cannot_clear_obstacles():
    kg=complete_scene();kg.dynamic.set((K.works,K.hasType,K.Accident))
    kg.dynamic.set((K.works,K.hasEgoClearance,Literal(True)))
    row=next(r for r in kg.restrictions() if r.source==str(K.works))
    assert row.category=='accident'


def test_eq14_initial_box_against_independent_initial_and_control_corner_enumeration():
    model=PointMassModel(.2);lo=np.array([0,4,-1,-.5]);hi=np.array([1,5,1,.5])
    result=input_effect(model,2).project_initial_box(model,lo,hi,2)
    A=np.array([[1,.2,0,0],[0,1,0,0],[0,0,1,.2],[0,0,0,1]])
    B=np.array([[.02,0],[.2,0],[0,.02],[0,.2]])
    controls=list(itertools.product([-4,2],[-2,2]));direct=[]
    for mask in itertools.product([0,1],repeat=4):
        initial=np.where(mask,hi,lo)
        for u,v in itertools.product(controls,repeat=2):direct.append(A@(A@initial+B@u)+B@v)
    assert len(direct)==256
    for d in np.random.default_rng(31).normal(size=(40,4)):
        assert result.support(d)==pytest.approx(np.max(np.array(direct)@d),abs=1e-10)
    with pytest.raises(ValueError):input_effect(model,2).project_initial_box(model,hi,lo,2)


def test_eq29_printed_and_prose_readings_have_independent_hand_calculated_costs():
    # p=(0,1,4,9), D2=(2,2), D3=(0), sum p^2=98.
    assert position_objective([0,1,4,9],[0]*4,1,TrajectoryWeights(1,2,5))==498
    assert position_objective([0,1,4,9],[0]*4,1,TrajectoryWeights(1,2,5,'printed_beta2'))==204
    with pytest.raises(ValueError):TrajectoryWeights(1,2,5,'undocumented')


@pytest.mark.parametrize('reading',['three_weights','printed_beta2'])
def test_optimizer_executes_selected_eq29_objective(reading):
    model=PointMassModel(.5);regions=[Point(0,0),box(1.5,-.2,3.5,.2),box(3.5,-.2,6.5,.2)]
    weights=TrajectoryWeights(1,2,5,reading)
    result=optimize_trajectory(PointState(0,4,0,0),regions,model,weights)
    assert result.feasible,result.message
    expected=position_objective([s.x for s in result.states],[r.centroid.x for r in regions],.5,weights)
    assert result.objective==pytest.approx(expected,abs=1e-7)


def test_unnumbered_metrics_and_actual_trial_denominators():
    values=sample_metrics([2,4,6],[1,-2,2],[0,.2,.5])
    assert values['average_speed']==4 and values['acceleration_rms']==pytest.approx(np.sqrt(3))
    assert values['max_jerk']==15
    rows=[{'metrics':{'success':1,'compliant_success':0}}, {'metrics':{'success':0,'compliant_success':0}}, {'status':'BLOCKED'}]
    assert aggregate_runs(rows)['collision_free_arrival_rate_percent']==50
    assert aggregate_runs(rows)['compliant_success_rate_percent']==0
    assert success_rate([]) is None and success_rate([1,1,0])==pytest.approx(200/3)


@pytest.mark.parametrize('reading',['three_weights','printed_beta2'])
def test_native_pipeline_records_and_uses_selected_formula_reading(tmp_path,reading):
    import json
    from kars.research.sumo import prepare_offline
    from kars.simulation import run_simulation
    overrides={'steps':6,'dt':.2,'grid':.25,'trajectory_objective_reading':reading}
    cache=prepare_offline(tmp_path/'offline.json',overrides)
    metrics=run_simulation('static','research',duration=.6,seed=1211,output=tmp_path/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    manifest=json.loads((tmp_path/'run/manifest.json').read_text())
    assert manifest['research_config']['trajectory_objective_reading']==reading
    assert metrics['planner_feasible_fraction']>0
    report=json.loads((tmp_path/'run/ontology_instances.json').read_text())
    assert report['valid'],report['issues']
    assert report['instance_counts_by_equation']['1']>0
