import numpy as np
import pytest
from shapely.geometry import box,Point
from kars.research.dynamics import PointState,PointMassModel
from kars.research.trajectory import finite_differences,TrajectoryWeights,optimize_trajectory,segment_valid
from kars.research.knowledge import Restriction


def test_polynomial_position_stencils_match_independent_analytic_values():
    dt=.2;t=np.arange(8)*dt;x=t**3
    acceleration,jerk=finite_differences(x,dt)
    np.testing.assert_allclose(acceleration,6*t[1:-1],atol=1e-10)
    np.testing.assert_allclose(jerk,np.full(5,6.),atol=1e-10)


def test_known_global_zero_objective_and_exact_joint_dynamics():
    model=PointMassModel(.2);initial=PointState(0,4,0,0)
    regions=[Point(0,0)]+[box(k*.8-.2,-.2,k*.8+.2,.2) for k in range(1,6)]
    result=optimize_trajectory(initial,regions,model,TrajectoryWeights(1,1,1))
    assert result.feasible,result.message
    assert result.objective<1e-7 # sum of nonnegative terms has known global lower bound zero.
    assert result.residual<1e-7
    # The longitudinal objective has infinitely many lateral minimizers. The
    # declared independent tie-break must avoid arbitrary lateral LP drift.
    np.testing.assert_allclose([s.y for s in result.states],0,atol=1e-6)
    for a,b,u in zip(result.states,result.states[1:],result.controls):
        np.testing.assert_allclose(b.vector(),model.A@a.vector()+model.B@u,atol=1e-8)


def test_incompatible_corridor_chain_is_rejected_instead_of_smoothed_through_it():
    result=optimize_trajectory(PointState(0,4,0,0),[Point(0,0),box(100,-1,101,1)],PointMassModel(.1),TrajectoryWeights(1,1,1))
    assert not result.feasible and 'No common continuous' in result.message


def test_quadratic_sweep_detects_obstacle_between_sampled_states_and_timed_red():
    q=PointState(0,8,0,0)
    obstacle=Restriction('spatial',box(.35,-.2,.45,.2),'thin obstacle')
    assert not segment_valid(q,[0,0],.1,[obstacle])
    assert segment_valid(q,[0,0],.1,[Restriction('spatial_temporal',obstacle.region,'expired',active=(-1,0))])
    assert not segment_valid(q,[0,0],.1,[Restriction('spatial_temporal_speed',obstacle.region,'red',(0,float('inf')),(0,.1))])


def test_quadratic_turn_extremum_is_checked_against_road_boundary():
    # Endpoints y=0, but parabola reaches 0.5 m at t=0.5.
    assert not segment_valid(PointState(0,1,0,2),[0,-4],1,[],box(-1,-.1,2,.4))


def test_terminal_conditions_are_enforced():
    model=PointMassModel(.5);initial=PointState(0,4,0,0);terminal=PointState(4,4,0,0,1)
    regions=[Point(0,0),box(1.5,-1,2.5,1),box(3.5,-1,4.5,1)]
    result=optimize_trajectory(initial,regions,model,TrajectoryWeights(1,1,1),terminal=terminal)
    assert result.feasible,result.message
    np.testing.assert_allclose(result.states[-1].vector(),terminal.vector(),atol=1e-8)
