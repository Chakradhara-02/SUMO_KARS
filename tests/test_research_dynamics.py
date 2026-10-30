import math
from types import SimpleNamespace
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from kars.research.dynamics import PointMassModel, PointState, StateBounds, InputBounds, RoadFrame


def test_matrix_transition_against_independent_ode():
    rng=np.random.default_rng(1211)
    for dt in [.01,.1,.7]:
        model=PointMassModel(dt,states=StateBounds((-100,-100),(100,100)))
        for _ in range(20):
            q=rng.uniform([-3,4,-4,-1],[3,12,4,1]);u=rng.uniform([-4,-2],[2,2])
            numerical=solve_ivp(lambda t,z:[z[1],u[0],z[3],u[1]], [0,dt],q,
                                rtol=1e-12,atol=1e-12).y[:,-1]
            actual=model.step(PointState.from_vector(q,2),u)
            np.testing.assert_allclose(actual.vector(),numerical,atol=1e-10)
            assert actual.time==pytest.approx(2+dt)


def test_continuous_derivative_and_independent_lateral_motion():
    q=PointState(1,8,2,-1);m=PointMassModel(.1)
    np.testing.assert_allclose(m.derivative(q,[2,1]),[8,2,-1,1])
    actual=m.step(q,[2,1])
    np.testing.assert_allclose(actual.vector(),[1.81,8.2,1.905,-.9])


def test_velocity_bounds_reject_instead_of_clipping_and_raw_dynamics_remain_linear():
    m=PointMassModel(1)
    with pytest.raises(ValueError,match='Next velocity'):m.step(PointState(0,1,0,0),[-4,0])
    raw=m.step(PointState(0,1,0,0),[-4,0],check_state_bounds=False)
    assert raw.vx==-3 and raw.x==-1
    with pytest.raises(ValueError,match='Initial velocity'):m.step(PointState(0,-1,0,0),[0,0])
    with pytest.raises(ValueError,match='Next velocity'):m.step(PointState(0,8,0,3),[0,2])
    assert m.step(PointState(0,8,0,0),[-4,-2]).vy==-2


@pytest.mark.parametrize('u',[[2.01,0],[-4.01,0],[0,2.01],[0,-2.01],[math.nan,0],[0],[0,0,0]])
def test_control_interval_validation(u):
    with pytest.raises(ValueError):PointMassModel().step(PointState(0,8,0,0),u)


@pytest.mark.parametrize('dt',[0,-1,math.nan,math.inf])
def test_invalid_time_steps(dt):
    with pytest.raises(ValueError):PointMassModel(dt)


def test_bounds_and_state_validation():
    with pytest.raises(ValueError):InputBounds((1,0),(0,1))
    with pytest.raises(ValueError):StateBounds((1,0),(0,1))
    with pytest.raises(ValueError):PointState(0,8,math.nan,0)
    with pytest.raises(ValueError):PointState.from_vector([0,8,0])


@pytest.mark.parametrize('heading',[0,37,90,180,270])
def test_sumo_frame_round_trip_preserves_world_position_and_velocity(heading):
    vehicle=SimpleNamespace(x=31.,y=-4.,speed=8.,heading=(heading+12)%360)
    frame=RoadFrame(10,-2,heading);q=frame.observe(vehicle,3);world=frame.world(q)
    np.testing.assert_allclose([world['x'],world['y'],world['speed']], [31,-4,8],atol=1e-10)
    assert world['heading']==pytest.approx(vehicle.heading)
    assert abs(q.vy)>0


def test_zero_control_evolution_for_arbitrary_initial_state():
    m=PointMassModel(.1);q=PointState(3,8,2,-.4,5)
    actual=m.free_evolution(q,30)
    np.testing.assert_allclose(actual.vector(),[27,8,.8,-.4])
    assert actual.time==8
