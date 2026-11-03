import numpy as np
import pytest
from shapely.geometry import Point,box
from kars.research.dynamics import PointState,PointMassModel
from kars.research.knowledge import ResearchKnowledge
from kars.research.planner import configuration_space
from kars.research.trajectory import segment_valid
from kars.research.adjustment import adjust_reachable_set
from kars.research.reachability import OfflineReachability
from kars.research.viability import refine_continuous_viability
from tools.probes.profile_research import fixture


@pytest.mark.parametrize('length,width',[(a,b) for a in (6,8,10) for b in (3,4.5,6)])
def test_previously_failed_construction_cases_have_verified_trajectory(length,width):
    planner,state,kg,allowed,center,ego,_=fixture(30)
    kg.add_obstacle('sensitivity_construction',box(116,-6.8,116+length,-6.8+width),category='construction')
    plan=planner.plan(state,kg,allowed,center,ego['length_m'],ego['width_m'])
    assert plan.feasible,plan.reason
    assert plan.trajectory.solver_diagnostics['certified']
    assert plan.trajectory.solver_diagnostics['validation']['failed_segments']==[]
    assert not plan.relaxed_sources


def test_default_resolution_viability_prunes_proven_stopping_counterexample():
    model=PointMassModel(.1);state=PointState(100,7.263384,0,0)
    graph=adjust_reachable_set(OfflineReachability.build(model,30,1).project(state,model.states),[],box(-100,-100,108.5,100)).graph
    bad=state
    for _ in range(2):bad=model.step(bad,[1.9,0])
    refined=refine_continuous_viability(graph,model)
    assert refined.graph and refined.removed_cells>0
    assert not any(d['layer']==2 and d['cell'].longitudinal.covers(Point(bad.x,bad.vx))
                   and d['cell'].lateral.covers(Point(bad.y,bad.vy)) for _,d in refined.graph.nodes(data=True))
    assert refined.scope=='outer necessary-condition pruning'


def test_optional_prepass_and_revision_are_configurable_and_do_not_relax_rules():
    planner,state,kg,allowed,center,ego,_=fixture(30,{'continuous_viability':True,'corridor_revision':False})
    result=planner.plan(state,kg,allowed,center,ego['length_m'],ego['width_m'])
    assert result.feasible,result.reason
    assert result.viability_diagnostics['certified']
    assert result.viability_diagnostics['all_states_certified'] is False
    assert not result.relaxed_sources


def test_exact_suffix_mode_is_separate_from_outer_pruning():
    model=PointMassModel(.2)
    g=OfflineReachability.build(model,2,.25).project(PointState(0,4,0,0),model.states)
    result=refine_continuous_viability(g,model,mode='exact')
    assert result.graph and result.scope.startswith('exact suffix')


def test_feasible_constant_lateral_centers_have_no_arbitrary_velocity_oscillation():
    planner,state,kg,allowed,center,ego,_=fixture(30)
    result=planner.plan(state,kg,allowed,center,ego['length_m'],ego['width_m'])
    assert result.feasible
    np.testing.assert_allclose([s.y for s in result.trajectory.states],state.y,atol=1e-9)
    np.testing.assert_allclose([s.vy for s in result.trajectory.states],0,atol=1e-8)
