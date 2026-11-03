import json
import xml.etree.ElementTree as ET
import pytest
from shapely.geometry import Point
from kars.research.sumo import static_knowledge
from kars.research.stage2 import prepare_stage2_network,paper_construction_areas,stage2_conditions


@pytest.mark.parametrize('cap',[80/3.6,60/3.6,30/3.6])
def test_paper_static_crosswalk_uses_the_condition_limit(cap):
    kg=static_knowledge({'paper_scenario':True,'experiment':{'kind':'static_speed','cap_mps':cap}})
    caps=[r.prohibited_velocity[0] for r in kg.restrictions() if r.prohibited_velocity and r.region.covers(Point(435,-4.8))]
    assert min(caps)==pytest.approx(cap)


def test_paper_construction_network_and_geometry_match_figure9(tmp_path):
    net=prepare_stage2_network(tmp_path,6,3.)
    root=ET.parse(net).getroot()
    assert len(root.findall("edge[@id='in']/lane"))==6
    areas=paper_construction_areas(100,-9)
    assert [list(a['center']) for a in areas]==[[130,-7.5],[178,-13.5]]
    assert all(a['length']==a['width']==6 for a in areas)


def test_stage2_matrix_covers_all_signal_and_braking_delays():
    rows=stage2_conditions()
    for kind,delays in [('red_to_green',range(1,7)),('green_to_red',range(1,5)),('lead_braking',range(1,5))]:
        assert {r['experiment'].get('switch_seconds',r['experiment'].get('onset_seconds')) for r in rows if r['experiment']['kind']==kind}==set(delays)
    assert any(r.get('pedestrian_standin') for r in rows)


def test_pedestrian_standin_is_a_protected_queried_rule_and_measured_intrusion():
    from kars.research.sumo import observe_knowledge,supported_rule_violation,settings
    from kars.research.knowledge import ResearchKnowledge
    from kars.research.dynamics import PointState
    from types import SimpleNamespace
    connection=SimpleNamespace(vehicle=SimpleNamespace(getNextTLS=lambda name:[]))
    config=settings({'pedestrian_standin':{'x':10.,'y_start':-4.8,'vy':0.,'size':.6,'begin':0.,'finish':2.}})
    kg=ResearchKnowledge();observe_knowledge(kg,connection,[],None,.1,config,'static')
    rules=kg.restrictions()
    assert any(r.category=='Pedestrian' and r.protected for r in rules)
    assert supported_rule_violation(PointState(11,0,-4.8,0,.1),5,1.8,rules)


def test_compact_graph_recording_preserves_the_selected_trajectory():
    from tools.probes.profile_research import fixture
    from kars.research.sumo import _snapshot
    from types import SimpleNamespace
    planner,state,kg,allowed,center,ego,_=fixture(30)
    plan=planner.plan(state,kg,allowed,center,ego['length_m'],ego['width_m'])
    assert plan.feasible
    vehicle=SimpleNamespace(record=lambda:{'id':'ego'},lane=1)
    full=_snapshot(plan,state,vehicle,kg)
    compact=_snapshot(plan,state,vehicle,kg,False)
    assert full['trajectory']==compact['trajectory']
    assert full['research']['trajectory_objective']==compact['research']['trajectory_objective']
    assert len(compact['raw'])<len(full['raw'])
