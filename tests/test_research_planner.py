import pytest
from rdflib import Literal
from shapely.geometry import box,LineString
from kars.research.dynamics import PointMassModel,PointState
from kars.research.reachability import OfflineReachability,OfflineDataUnavailable
from kars.research.knowledge import ResearchKnowledge,K
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights
from kars.research.planner import ResearchPlanner


def fixture(tmp_path):
    model=PointMassModel(.2);cache=tmp_path/'offline.json';OfflineReachability.build(model,6,.25).save(cache)
    planner=ResearchPlanner(cache,model,6,.25,CostWeights(1,1,1),TrajectoryWeights(1,1,1),.25)
    kg=ResearchKnowledge();kg.add_lane_slice('lane',box(-1,-3,50,3),6)
    return planner,kg,PointState(0,8,0,0),box(-10,-2,100,2),LineString([(-10,0),(100,0)])


def test_semantic_cap_mutation_changes_constraint_and_relevant_plan(tmp_path):
    planner,kg,state,allowed,center=fixture(tmp_path)
    kg.add_speed_zone('limit',box(5,-3,50,3),15)
    fast=planner.plan(state,kg,allowed,center,length=0,width=0)
    assert fast.feasible,fast.reason
    kg.static.set((K.limit,K.hasSpeedLimitValue,Literal(6.)))
    slow=planner.plan(state,kg,allowed,center,length=0,width=0)
    assert slow.restrictions[0].prohibited_velocity[0]==6
    assert not slow.feasible or max(s.vx for s in slow.trajectory.states[3:])<max(s.vx for s in fast.trajectory.states[3:])
    assert set(slow.adjustment.graph)!=set(fast.adjustment.graph)


def test_online_planner_requires_offline_artifact(tmp_path):
    with pytest.raises(OfflineDataUnavailable):
        ResearchPlanner(tmp_path/'missing',PointMassModel(.2),6,.25,CostWeights(1,1,1),TrajectoryWeights(1,1,1),.25)


def test_protected_vehicle_geometry_blocks_and_cannot_silently_disappear(tmp_path):
    planner,kg,state,allowed,center=fixture(tmp_path)
    kg.add_obstacle('pedestrian',box(0,-3,50,3),category='pedestrian')
    result=planner.plan(state,kg,allowed,center)
    assert not result.feasible and any(r.protected for r in result.restrictions)


def test_explicit_emergency_policy_relaxes_only_infrastructure_not_protected_participants(tmp_path):
    planner,kg,state,allowed,center=fixture(tmp_path)
    kg.add_obstacle('construction',box(-1,-3,50,3),category='construction')
    assert not planner.plan(state,kg,allowed,center).feasible
    planner.emergency_relax_infrastructure=True
    relaxed=planner.plan(state,kg,allowed,center)
    assert relaxed.feasible and relaxed.relaxed_sources
    kg.add_obstacle('pedestrian',box(-1,-3,50,3),category='pedestrian')
    protected=planner.plan(state,kg,allowed,center)
    assert not protected.feasible and any(r.protected for r in protected.restrictions)
