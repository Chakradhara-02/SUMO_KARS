import pytest
import numpy as np
from rdflib import Literal
from shapely.geometry import box,LineString
from kars.research.dynamics import PointMassModel,PointState
from kars.research.reachability import OfflineReachability,OfflineDataUnavailable
from kars.research.knowledge import ResearchKnowledge,K
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights
from kars.research.planner import ResearchPlanner
from kars.research.sumo import static_knowledge


def fixture(tmp_path):
    model=PointMassModel(.2);cache=tmp_path/'offline.json';OfflineReachability.build(model,6,.25).save(cache)
    planner=ResearchPlanner(cache,model,6,.25,CostWeights(1,1,1),TrajectoryWeights(1,1,1),.25)
    kg=ResearchKnowledge();kg.add_lane_slice('lane',box(-1,-3,50,3),6)
    return planner,kg,PointState(0,8,0,0),box(-10,-2,100,2),LineString([(-10,0),(100,0)])


def test_failed_budget_stage_is_included_in_timing(tmp_path,monkeypatch):
    from types import SimpleNamespace
    import kars.research.planner as module
    from kars.research.search import SearchBudgetExceeded
    planner,kg,state,allowed,center=fixture(tmp_path)
    monkeypatch.setattr(module,"optimize_trajectory",
                        lambda *args,**kwargs:SimpleNamespace(feasible=False,message="forced failed solve"))
    def exceeded(*args,**kwargs):
        raise SearchBudgetExceeded("forced budget exception")
    monkeypatch.setattr(module,"witness_dynamic_programming",exceeded)
    result=planner.plan(state,kg,allowed,center,length=0,width=0)
    assert not result.feasible and "forced budget exception" in result.reason
    assert any(name.startswith("witness_dp") for name in result.timings_ms)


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


def test_identical_extracted_constraints_bypass_preserves_plan_but_removal_changes_it(tmp_path):
    planner,kg,state,allowed,center=fixture(tmp_path)
    kg.add_speed_zone('limit',box(5,-3,50,3),15)
    semantic=planner.plan(state,kg,allowed,center,length=0,width=0)
    class Direct:
        def __init__(self,rows):self.rows=rows
        def restrictions(self):return self.rows
    direct=planner.plan(state,Direct(kg.restrictions()),allowed,center,length=0,width=0)
    assert semantic.feasible and direct.feasible
    assert set(semantic.adjustment.graph)==set(direct.adjustment.graph)
    np.testing.assert_allclose([s.vector() for s in semantic.trajectory.states],
                               [s.vector() for s in direct.trajectory.states],atol=1e-7)
    kg.static.set((K.limit,K.hasSpeedLimitValue,Literal(6.)))
    restricted=planner.plan(state,kg,allowed,center,length=0,width=0)
    removed=planner.plan(state,Direct([]),allowed,center,length=0,width=0)
    assert removed.feasible
    assert set(restricted.adjustment.graph)!=set(removed.adjustment.graph)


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


def test_one_metre_cells_preserve_centered_safe_lane_for_wide_vehicle(tmp_path):
    model=PointMassModel(.2);cache=tmp_path/'offline.json';OfflineReachability.build(model,6,1).save(cache)
    planner=ResearchPlanner(cache,model,6,1,CostWeights(1,1,1),TrajectoryWeights(.1,.3,1),.25)
    result=planner.plan(PointState(100,3.8,-4.8,0),static_knowledge(),box(13,-8.53,1000,-1.07),
                        LineString([(-100,-4.8),(1100,-4.8)]),length=13,width=2.13)
    assert result.feasible,result.reason
