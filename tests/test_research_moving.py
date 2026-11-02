from shapely.geometry import box,Point
import pytest
from kars.research.knowledge import ResearchKnowledge,Restriction
from kars.research.dynamics import PointState
from kars.research.planner import configuration_space
from kars.research.restrictions import restriction_at
from kars.research.trajectory import segment_valid


def test_moving_vehicle_grazing_collision_is_detected_between_states():
    kg=ResearchKnowledge();kg.add_vehicle('other',PointState(0,10,0,0),4,1.8,1,.1)
    restrictions=[configuration_space(r,5,1.8) for r in kg.restrictions()]
    assert all(r.motion==(10.,0.) for r in restrictions)
    assert not segment_valid(PointState(5.25,0,1.8001,-.02),[0,1],.1,restrictions)
    assert segment_valid(PointState(5.25,0,3.,0),[0,0],.1,restrictions)


def test_vehicle_motion_survives_sparql_and_configuration_inflation():
    kg=ResearchKnowledge();kg.add_vehicle('other',PointState(20,3,4,-1,2),4,1.8,1,.1)
    restrictions=kg.restrictions()
    assert len(restrictions)==2
    for r in restrictions:
        assert r.motion==(3.,-1.)
        inflated=configuration_space(r,5,1.8)
        at=restriction_at(inflated,2.03)
        assert at.region.bounds==pytest.approx((16.09,2.17,25.09,5.77))
        assert at.motion==inflated.motion


def test_timed_expired_moving_restriction_remains_inactive():
    r=Restriction('spatial_temporal',box(0,-1,2,1),'moving',active=(-1,0),motion=(10,0))
    assert segment_valid(PointState(0,0,0,0),[0,0],.1,[r])
