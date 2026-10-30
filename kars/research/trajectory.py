"""Section IV-C: position finite differences, geometric bounds, SQP.

Interpretation: Eq. 29 uses three independent declared beta coefficients and
sums of squared stencil values. Eq. 31's x_(p-3) means p_(k-3). The paper does
not identify a software solver; SciPy SLSQP supplies the stated SQP family.
Four-state dynamics and input/state bounds are additionally enforced jointly.
"""
from dataclasses import dataclass
import math
from functools import lru_cache
import numpy as np
from scipy.optimize import minimize,linprog,Bounds,LinearConstraint
from shapely.geometry import Point
from .dynamics import PointState


@dataclass(frozen=True)
class TrajectoryWeights:
    acceleration: float
    jerk: float
    reference: float
    reading: str = 'three_weights'

    def __post_init__(self):
        if not all(math.isfinite(v) and v>=0 for v in (self.acceleration,self.jerk,self.reference)):
            raise ValueError('Explicit finite nonnegative trajectory weights required')
        if self.reading not in ('three_weights','printed_beta2'):raise ValueError('Unknown Eq. 29 reading')

    @property
    def reference_coefficient(self):return self.jerk if self.reading=='printed_beta2' else self.reference


@dataclass
class TrajectoryResult:
    feasible: bool
    states: list
    controls: np.ndarray
    objective: float | None
    residual: float | None
    message: str


def finite_differences(positions,dt):
    values=np.asarray(positions,dtype=float)
    return np.diff(values,n=2)/dt**2,np.diff(values,n=3)/dt**3


def position_objective(positions,reference,dt,weights):
    """Eq. 29-31; U/J are vectors, squared means sum of squared entries."""
    acceleration,jerk=finite_differences(positions,dt)
    deviation=np.asarray(positions)-np.asarray(reference)
    return _objective_terms(acceleration,jerk,deviation,weights)


def _objective_terms(acceleration,jerk,deviation,weights):
    return float(weights.acceleration*np.sum(acceleration**2)+weights.jerk*np.sum(jerk**2)
                 +weights.reference_coefficient*np.sum(deviation**2))


@lru_cache(maxsize=2048)
def _boundary_segments(geometry):
    if geometry.geom_type=='Polygon':
        rings=[geometry.exterior,*geometry.interiors]
        return tuple((a,b) for ring in rings for a,b in zip(ring.coords,list(ring.coords)[1:]))
    if hasattr(geometry,'geoms'):return tuple(edge for g in geometry.geoms for edge in _boundary_segments(g))
    return ()


def _roots(a,b,c,dt):
    roots=[]
    if abs(a)<1e-12:
        if abs(b)>1e-12:roots=[-c/b]
    else:
        discriminant=b*b-4*a*c
        if discriminant>=-1e-10:
            root=math.sqrt(max(0,discriminant));roots=[(-b-root)/(2*a),(-b+root)/(2*a)]
    return [max(0.,min(dt,t)) for t in roots if -1e-9<=t<=dt+1e-9]


def segment_valid(state,control,dt,restrictions,allowed=None):
    """Check quadratic motion at every polygon/time/speed crossing interval.

    This avoids a dense-sampling loophole between discrete planning states for
    piecewise-constant acceleration and polygonal forbidden/allowed regions.
    Geometry is a point-mass constraint; callers must inflate physical obstacles.
    """
    p=np.array([state.x,state.y]);v=np.array([state.vx,state.vy]);u=np.asarray(control)
    times={0.,float(dt)}
    shapes=[r.region for r in restrictions]+([allowed] if allowed is not None else [])
    for geometry in shapes:
        for a,b in _boundary_segments(geometry):
            normal=np.array([b[1]-a[1],a[0]-b[0]])
            times.update(_roots(.5*normal@u,normal@v,normal@(p-np.array(a)),dt))
    for r in restrictions:
        if r.active:
            times.update(t-state.time for t in r.active if 0<t-state.time<dt)
        if r.prohibited_velocity:
            for limit in r.prohibited_velocity:
                if math.isfinite(limit):times.update(_roots(0,u[0],state.vx-limit,dt))
    ordered=sorted(times);probes=ordered+[(a+b)/2 for a,b in zip(ordered,ordered[1:])]
    for t in probes:
        xy=p+v*t+.5*u*t*t;point=Point(*xy);vx=state.vx+u[0]*t
        if allowed is not None and not allowed.covers(point):return False
        for r in restrictions:
            if not r.region.covers(point):continue
            if r.active and not r.active[0]<=state.time+t<r.active[1]:continue
            if r.prohibited_velocity and not r.prohibited_velocity[0]+1e-8<vx<r.prohibited_velocity[1]:continue
            return False
    return True


def optimize_trajectory(initial,regions,model,weights,restrictions=(),allowed=None,terminal=None):
    count=len(regions)
    if count<2:return TrajectoryResult(False,[],np.empty((0,2)),None,None,'No temporal corridor')
    if not model.states.contains(initial):return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Initial state outside speed bounds')
    # Eliminate equality-constrained state variables exactly. Controls are the
    # only decision variables, z_k = A^k z0 + sum A^(k-1-j) B u_j.
    # This is the same joint-dynamics QP with a much smaller dense SQP system.
    nvars=2*(count-1);effect=np.zeros((4*count,nvars));free=np.empty(4*count)
    lower=np.empty(4*count);upper=np.empty(4*count)
    for k,region in enumerate(regions):
        a,b,c,d=region.bounds
        lower[4*k:4*k+4]=[a,model.states.velocity_lower[0],b,model.states.velocity_lower[1]]
        upper[4*k:4*k+4]=[c,model.states.velocity_upper[0],d,model.states.velocity_upper[1]]
        free[4*k:4*k+4]=np.linalg.matrix_power(model.A,k)@initial.vector()
        for j in range(k):effect[4*k:4*k+4,2*j:2*j+2]=np.linalg.matrix_power(model.A,k-j-1)@model.B
    if not regions[0].covers(Point(initial.x,initial.y)):
        return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Initial state outside corridor')
    if terminal is not None:
        if not regions[-1].covers(Point(terminal.x,terminal.y)) or not model.states.contains(terminal):
            return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Terminal state outside corridor/bounds')
        lower[-4:]=upper[-4:]=terminal.vector()
    lo=lower[4:]-free[4:];hi=upper[4:]-free[4:];constraints=effect[4:]
    fixed=np.abs(hi-lo)<1e-12
    bounds=list(zip(model.inputs.lower,model.inputs.upper))*(count-1)
    feasible=linprog(np.zeros(nvars),A_ub=np.vstack([constraints[~fixed],-constraints[~fixed]]),
        b_ub=np.r_[hi[~fixed],-lo[~fixed]],A_eq=constraints[fixed] if fixed.any() else None,
        b_eq=lo[fixed] if fixed.any() else None,bounds=bounds,method='highs')
    if not feasible.success:return TrajectoryResult(False,[],np.empty((0,2)),None,None,'No common continuous dynamics witness: '+feasible.message)
    X=effect[::4];free_x=free[::4]
    D2=np.diff(X,n=2,axis=0)/model.dt**2;D3=np.diff(X,n=3,axis=0)/model.dt**3
    c2=np.diff(free_x,n=2)/model.dt**2;c3=np.diff(free_x,n=3)/model.dt**3
    reference=np.array([r.centroid.x for r in regions]);deviation=free_x-reference
    H=weights.acceleration*(D2.T@D2)+weights.jerk*(D3.T@D3)+weights.reference_coefficient*(X.T@X)
    linear=weights.acceleration*D2.T@c2+weights.jerk*D3.T@c3+weights.reference_coefficient*X.T@deviation
    scale=max(1.,float(np.max(np.abs(H)))/1000.)
    objective=lambda u:_objective_terms(D2@u+c2,D3@u+c3,X@u+deviation,weights)
    solver_constraints=[]
    if fixed.any():solver_constraints.append(LinearConstraint(constraints[fixed],lo[fixed],hi[fixed]))
    if (~fixed).any():solver_constraints.append(LinearConstraint(constraints[~fixed],lo[~fixed],hi[~fixed]))
    result=minimize(lambda u:objective(u)/scale,feasible.x,jac=lambda u:2*(H@u+linear)/scale,
        method='SLSQP',bounds=bounds,constraints=solver_constraints,
        options={'maxiter':1000,'ftol':1e-13})
    u=result.x.copy()
    # Eq. 29 constrains only longitudinal positions. Choose the closest lateral
    # corridor centres among its nonunique minimizers in a separate QP. The
    # separable point-mass dynamics let us keep every longitudinal control and
    # the primary objective exactly unchanged. This tie-break is an explicit
    # engineering choice, not a lateral objective specified by the paper.
    lateral_rows=np.array([i for i in range(4,4*count) if i%4 in (2,3)])
    lateral_matrix=effect[lateral_rows,1::2]
    lateral_lo=lower[lateral_rows]-free[lateral_rows]
    lateral_hi=upper[lateral_rows]-free[lateral_rows]
    lateral_fixed=np.abs(lateral_hi-lateral_lo)<1e-12
    lateral_constraints=[]
    for mask in (lateral_fixed,~lateral_fixed):
        if mask.any():lateral_constraints.append(LinearConstraint(lateral_matrix[mask],lateral_lo[mask],lateral_hi[mask]))
    Y=effect[2::4,1::2]
    offset=free[2::4]-np.array([r.centroid.y for r in regions])
    lateral=minimize(lambda ay:float(np.sum((Y@ay+offset)**2)),u[1::2],
        jac=lambda ay:2*Y.T@(Y@ay+offset),method='SLSQP',
        bounds=[(model.inputs.lower[1],model.inputs.upper[1])]*(count-1),
        constraints=lateral_constraints,options={'maxiter':500,'ftol':1e-13})
    if lateral.success:
        candidate=u.copy();candidate[1::2]=lateral.x
        candidate_z=free+effect@candidate
        candidate_states=[PointState.from_vector(candidate_z[k*4:k*4+4],initial.time+k*model.dt) for k in range(count)]
        if (np.all(candidate_z[4:]>=lower[4:]-1e-8) and np.all(candidate_z[4:]<=upper[4:]+1e-8)
            and all(segment_valid(s,c,model.dt,restrictions,allowed) for s,c in zip(candidate_states,candidate.reshape(-1,2)))):
            u=candidate
    z=free+effect@u
    residual=max(float(np.max(lower[4:]-z[4:])),float(np.max(z[4:]-upper[4:])),0.)
    states=[PointState.from_vector(z[k*4:k*4+4],initial.time+k*model.dt) for k in range(count)]
    controls=u.reshape(-1,2)
    for a,b,control in zip(states,states[1:],controls):
        residual=max(residual,float(np.max(np.abs(b.vector()-model.A@a.vector()-model.B@control))))
    valid=bool(result.success and residual<1e-7)
    valid &= all(model.inputs.contains(control) for control in controls)
    valid &= all(r.buffer(1e-8).covers(Point(s.x,s.y)) for r,s in zip(regions,states))
    valid &= all(segment_valid(s,control,model.dt,restrictions,allowed) for s,control in zip(states,controls))
    return TrajectoryResult(valid,states if valid else [],controls if valid else np.empty((0,2)),
                            objective(u) if valid else None,residual,str(result.message) if valid else 'SQP/geometry validation failed: '+str(result.message))
