import pytest
from rdflib import Literal
from shapely.geometry import Point,box
from kars.research.sumo import static_knowledge
from kars.research.knowledge import ResearchKnowledge,Restriction,K
from kars.research.dynamics import PointState
from kars.research.restrictions import restriction_at
from kars.research.trajectory import segment_valid


@pytest.mark.parametrize('speed',[80,60,30])
@pytest.mark.parametrize('paper',[False,True])
def test_static_limit_controls_crosswalk_in_both_research_entry_paths(speed,paper):
    kg=static_knowledge({'paper_scenario':paper,'experiment':{'kind':'static_speed','cap_mps':speed/3.6}})
    for p in (Point(70,-4.8),Point(435,-4.8)):
        caps=[r.prohibited_velocity[0] for r in kg.restrictions() if r.prohibited_velocity and r.region.covers(p)]
        assert min(caps)==pytest.approx(speed/3.6)


def test_accelerating_actor_collision_between_separated_endpoints():
    r=Restriction('spatial_temporal',box(.65,-.1,.75,.1),'braking',active=(0,1),motion=(0.,0.))
    object.__setattr__(r,'acceleration',(-2.,0.))
    assert not segment_valid(PointState(0,0,0,0),[0,0],1,[r])


def test_braking_broadcast_is_queried_and_changes_operational_forecast():
    kg=ResearchKnowledge();kg.publish_braking_intent('lead',1.,2.,duration=2.)
    kg.add_vehicle('lead',PointState(0,10,0,0),4,1.8,40,.1)
    def front(t):
        active=[restriction_at(r,t).region.bounds[2] for r in kg.restrictions() if r.active and r.active[0]<=t<r.active[1]]
        assert len(active)==1
        return active[0]
    assert front(2)==pytest.approx(19.)
    assert front(3)==pytest.approx(26.)
    assert front(4)==pytest.approx(32.)
    kg.dynamic.set((K.lead_braking_intent,K.plannedDeceleration,Literal(4.)))
    kg.add_vehicle('lead',PointState(0,10,0,0),4,1.8,40,.1)
    assert front(2)==pytest.approx(18.)
