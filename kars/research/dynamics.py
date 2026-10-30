"""Chen et al. Eq. 11-13: two independent double integrators, SI units.

State ordering is (x, vx, y, vy). Bounds are checked, never implemented by
clipping a state: clipping would break the superposition used in Eq. 15.
"""
from dataclasses import dataclass
import math
import numpy as np


def _finite(values, name):
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError(f'{name} must contain only finite values')


@dataclass(frozen=True)
class PointState:
    x: float
    vx: float
    y: float
    vy: float
    time: float = 0.

    def __post_init__(self):
        _finite((self.x, self.vx, self.y, self.vy, self.time), 'state')

    def vector(self):
        return np.array([self.x, self.vx, self.y, self.vy], dtype=float)

    @classmethod
    def from_vector(cls, vector, time=0.):
        if np.shape(vector) != (4,):
            raise ValueError('Expected exactly (x, vx, y, vy)')
        return cls(*map(float, vector), time=float(time))


@dataclass(frozen=True)
class InputBounds:
    lower: tuple[float, float] = (-4., -2.)
    upper: tuple[float, float] = (2., 2.)

    def __post_init__(self):
        if len(self.lower) != 2 or len(self.upper) != 2:
            raise ValueError('Input bounds require ax and ay')
        _finite((*self.lower, *self.upper), 'input bounds')
        if any(a > b for a, b in zip(self.lower, self.upper)):
            raise ValueError('Reversed input interval')

    def contains(self, acceleration, tolerance=1e-10):
        u = np.asarray(acceleration, dtype=float)
        return u.shape == (2,) and bool(np.all(np.isfinite(u)) and
            np.all(u >= np.array(self.lower)-tolerance) and np.all(u <= np.array(self.upper)+tolerance))


@dataclass(frozen=True)
class StateBounds:
    velocity_lower: tuple[float, float] = (0., -3.)
    velocity_upper: tuple[float, float] = (22.2222222222, 3.)

    def __post_init__(self):
        if len(self.velocity_lower) != 2 or len(self.velocity_upper) != 2:
            raise ValueError('Velocity bounds require vx and vy')
        _finite((*self.velocity_lower, *self.velocity_upper), 'velocity bounds')
        if any(a > b for a, b in zip(self.velocity_lower, self.velocity_upper)):
            raise ValueError('Reversed velocity interval')

    def contains(self, state, tolerance=1e-10):
        v = np.array([state.vx, state.vy])
        return bool(np.all(v >= np.array(self.velocity_lower)-tolerance) and
                    np.all(v <= np.array(self.velocity_upper)+tolerance))


class PointMassModel:
    def __init__(self, dt=.1, inputs=None, states=None):
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError('dt must be finite and positive')
        self.dt = float(dt)
        self.inputs = inputs or InputBounds()
        self.states = states or StateBounds()
        self.A = np.array([[1,dt,0,0], [0,1,0,0], [0,0,1,dt], [0,0,0,1]], dtype=float)
        self.B = np.array([[dt*dt/2,0], [dt,0], [0,dt*dt/2], [0,dt]], dtype=float)
        self.A.setflags(write=False)
        self.B.setflags(write=False)

    @staticmethod
    def derivative(state, acceleration):
        u = np.asarray(acceleration, dtype=float)
        if u.shape != (2,):
            raise ValueError('Expected (ax, ay)')
        _finite(u, 'acceleration')
        return np.array([state.vx, u[0], state.vy, u[1]], dtype=float)

    def step(self, state, acceleration, check_state_bounds=True):
        if not self.inputs.contains(acceleration):
            raise ValueError('Control outside acceleration bounds')
        if check_state_bounds and not self.states.contains(state):
            raise ValueError('Initial velocity outside state bounds')
        result = PointState.from_vector(self.A @ state.vector() + self.B @ acceleration, state.time+self.dt)
        if check_state_bounds and not self.states.contains(result):
            raise ValueError('Next velocity outside state bounds')
        return result

    def free_evolution(self, state, steps):
        if not isinstance(steps, int) or steps < 0:
            raise ValueError('steps must be a nonnegative integer')
        return PointState.from_vector(np.linalg.matrix_power(self.A, steps) @ state.vector(),
                                      state.time+steps*self.dt)


@dataclass(frozen=True)
class RoadFrame:
    """Fixed straight-road Frenet frame; SUMO headings are clockwise from north.

    Curved-road motion needs a varying frame and is deliberately not accepted
    as an exact linear point-mass reproduction by this adapter.
    """
    origin_x: float = 0.
    origin_y: float = 0.
    heading: float = 90.

    def __post_init__(self):
        _finite((self.origin_x, self.origin_y, self.heading), 'road frame')

    def basis(self):
        h = math.radians(self.heading)
        return np.array([[math.sin(h), -math.cos(h)], [math.cos(h), math.sin(h)]])

    def observe(self, vehicle, time):
        basis = self.basis()
        position = basis.T @ (np.array([vehicle.x,vehicle.y])-np.array([self.origin_x,self.origin_y]))
        h = math.radians(vehicle.heading)
        velocity = basis.T @ (vehicle.speed*np.array([math.sin(h),math.cos(h)]))
        return PointState(position[0],velocity[0],position[1],velocity[1],time)

    def world(self, state):
        basis = self.basis()
        position = basis @ np.array([state.x,state.y])+np.array([self.origin_x,self.origin_y])
        velocity = basis @ np.array([state.vx,state.vy])
        heading = math.degrees(math.atan2(velocity[0],velocity[1])) % 360 if np.linalg.norm(velocity)>1e-10 else self.heading
        return {'x':float(position[0]),'y':float(position[1]),'speed':float(np.linalg.norm(velocity)),
                'heading':heading,'time':state.time}
