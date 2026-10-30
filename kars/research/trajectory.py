"""Section IV-C: position finite differences, geometric bounds, SQP.

Interpretation: Eq. 29 uses three independent declared beta coefficients and
sums of squared stencil values. Eq. 31's x_(p-3) means p_(k-3). The paper does
not identify a software solver; SciPy SLSQP supplies the stated SQP family.
Four-state dynamics and input/state bounds are additionally enforced jointly.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.optimize import minimize,linprog,Bounds,LinearConstraint
from shapely.geometry import Point
from .dynamics import PointState


@dataclass(frozen=True)
class TrajectoryWeights:
    acceleration: float
    jerk: float
    reference: float

    def __post_init__(self):
        if not all(math.isfinite(v) and v>=0 for v in (self.acceleration,self.jerk,self.reference)):
            raise ValueError('Explicit finite nonnegative trajectory weights required')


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


def _boundary_segments(geometry):
    if geometry.geom_type=='Polygon':
        rings=[geometry.exterior,*geometry.interiors]
        return [(a,b) for ring in rings for a,b in zip(ring.coords,list(ring.coords)[1:])]
    if hasattr(geometry,'geoms'):return [edge for g in geometry.geoms for edge in _boundary_segments(g)]
    return []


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
    nvars=4*count+2*(count-1);lower=np.empty(nvars);upper=np.empty(nvars)
    for k,region in enumerate(regions):
        a,b,c,d=region.bounds
        lower[4*k:4*k+4]=[a,model.states.velocity_lower[0],b,model.states.velocity_lower[1]]
        upper[4*k:4*k+4]=[c,model.states.velocity_upper[0],d,model.states.velocity_upper[1]]
    if not regions[0].covers(Point(initial.x,initial.y)):
        return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Initial state outside corridor')
    lower[:4]=upper[:4]=initial.vector()
    if terminal is not None:
        if not regions[-1].covers(Point(terminal.x,terminal.y)) or not model.states.contains(terminal):
            return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Terminal state outside corridor/bounds')
        lower[4*(count-1):4*count]=upper[4*(count-1):4*count]=terminal.vector()
    for k in range(count-1):
        lower[4*count+2*k:4*count+2*k+2]=model.inputs.lower
        upper[4*count+2*k:4*count+2*k+2]=model.inputs.upper
    equal=np.zeros((4*(count-1),nvars))
    for k in range(count-1):
        equal[4*k:4*k+4,4*k:4*k+4]=-model.A
        equal[4*k:4*k+4,4*(k+1):4*(k+1)+4]=np.eye(4)
        equal[4*k:4*k+4,4*count+2*k:4*count+2*k+2]=-model.B
    feasible=linprog(np.zeros(nvars),A_eq=equal,b_eq=np.zeros(len(equal)),bounds=list(zip(lower,upper)),method='highs')
    if not feasible.success:return TrajectoryResult(False,[],np.empty((0,2)),None,None,'No common continuous dynamics witness: '+feasible.message)
    selector=np.zeros((count,nvars));selector[np.arange(count),4*np.arange(count)]=1
    D2=np.diff(selector,n=2,axis=0)/model.dt**2;D3=np.diff(selector,n=3,axis=0)/model.dt**3
    reference=np.array([r.centroid.x for r in regions])
    H=weights.acceleration*(D2.T@D2)+weights.jerk*(D3.T@D3)+weights.reference*(selector.T@selector)
    linear=weights.reference*selector.T@reference
    scale=max(1.,float(np.max(np.abs(H)))/1000.)
    objective=lambda z:float(weights.acceleration*np.sum((D2@z)**2)+weights.jerk*np.sum((D3@z)**2)+weights.reference*np.sum((selector@z-reference)**2))
    result=minimize(lambda z:objective(z)/scale,feasible.x,jac=lambda z:2*(H@z-linear)/scale,
        method='SLSQP',bounds=Bounds(lower,upper),constraints=[LinearConstraint(equal,0,0)],
        options={'maxiter':1000,'ftol':1e-13})
    z=result.x;residual=max(float(np.max(np.abs(equal@z))),float(np.max(lower-z)),float(np.max(z-upper)),0.)
    states=[PointState.from_vector(z[k*4:k*4+4],initial.time+k*model.dt) for k in range(count)]
    controls=z[count*4:].reshape(-1,2)
    valid=bool(result.success and residual<1e-7)
    valid &= all(r.buffer(1e-8).covers(Point(s.x,s.y)) for r,s in zip(regions,states))
    valid &= all(segment_valid(s,u,model.dt,restrictions,allowed) for s,u in zip(states,controls))
    return TrajectoryResult(valid,states if valid else [],controls if valid else np.empty((0,2)),
                            objective(z) if valid else None,residual,str(result.message) if valid else 'SQP/geometry validation failed: '+str(result.message))
