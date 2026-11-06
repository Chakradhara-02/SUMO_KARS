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
from shapely.geometry import Point,box
from .dynamics import PointState
from .quadratic import solve_quadratic
from .reachability import advance_axis
from .viability import predecessor_axis,convex_intersection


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
    solver_diagnostics: dict | None = None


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
    """Legacy floating-point event-partition check for quadratic point motion.

    The known narrow speed/time boundary gap is preserved for comparison.
    The optional interval alternative is in safety.py. Callers inflate bodies.
    """
    p=np.array([state.x,state.y]);v=np.array([state.vx,state.vy]);u=np.asarray(control)
    def probes_for(geometry,origin,velocity,extra=(),acceleration=None):
        acceleration=u if acceleration is None else acceleration
        times={0.,float(dt),*extra}
        for a,b in _boundary_segments(geometry):
            normal=np.array([b[1]-a[1],a[0]-b[0]])
            times.update(_roots(.5*normal@acceleration,normal@velocity,normal@(origin-np.array(a)),dt))
        ordered=sorted(times)
        return ordered+[(a+b)/2 for a,b in zip(ordered,ordered[1:])]
    if allowed is not None:
        for t in probes_for(allowed,p,v):
            if not allowed.covers(Point(*(p+v*t+.5*u*t*t))):return False
    for r in restrictions:
        if r.active and (r.active[1]<=state.time or r.active[0]>state.time+dt):continue
        # Transform ego motion into the translating obstacle's reference frame.
        motion=getattr(r,'motion',None)
        velocity=np.asarray(motion if motion is not None else (0.,0.))
        actor_acceleration=np.asarray(getattr(r,'acceleration',None) or (0.,0.))
        delta=state.time-getattr(r,'reference_time',0.)
        origin=p-velocity*delta-.5*actor_acceleration*delta**2
        relative=v-velocity-actor_acceleration*delta;relative_acceleration=u-actor_acceleration
        extrema=[0.,float(dt)]
        for i in (0,1):
            if abs(relative_acceleration[i])>1e-12 and 0<-relative[i]/relative_acceleration[i]<dt:extrema.append(-relative[i]/relative_acceleration[i])
        positions=np.array([origin+relative*t+.5*relative_acceleration*t*t for t in extrema])
        a,b=positions.min(axis=0);c,d=positions.max(axis=0);e,f,g,h=r.region.bounds
        if c<e or g<a or d<f or h<b:continue
        extra=[]
        if r.active:extra.extend(t-state.time for t in r.active if 0<t-state.time<dt)
        if r.prohibited_velocity:
            for limit in r.prohibited_velocity:
                if math.isfinite(limit):extra.extend(_roots(0,u[0],state.vx-limit,dt))
        for t in probes_for(r.region,origin,relative,extra,relative_acceleration):
            if r.active and not r.active[0]<=state.time+t<r.active[1]:continue
            if r.prohibited_velocity and not r.prohibited_velocity[0]+1e-8<state.vx+u[0]*t<r.prohibited_velocity[1]:continue
            if r.region.covers(Point(*(origin+relative*t+.5*relative_acceleration*t*t))):return False
    return True


@lru_cache(maxsize=16)
def _state_effects(count,dt):
    """Immutable exact A^k and control-convolution matrices for Eq. 11."""
    effect=np.zeros((4*count,2*(count-1)));free=np.zeros((4*count,4))
    for k in range(count):
        free[4*k:4*k+4]=np.array([[1,k*dt,0,0],[0,1,0,0],[0,0,1,k*dt],[0,0,0,1]])
        for j in range(k):
            position=(k-j-.5)*dt*dt
            effect[4*k:4*k+4,2*j:2*j+2]=[[position,0],[dt,0],[0,position],[0,dt]]
    effect.setflags(write=False);free.setflags(write=False)
    return effect,free


def revise_corridor(initial,regions,model):
    """Fig. 5b reconstruction: exact axial forward/backward state propagation.

    Projects compatible history/suffix polygons back to each position bound.
    For the independent Eq. 11 axes and rectangular layer bounds this gives
    the same ranges as full-horizon min/max LPs, without 4 LPs per layer.
    The paper does not specify this revision algorithm.
    """
    axes=[]
    for axis,(position,velocity) in enumerate(((initial.x,initial.vx),(initial.y,initial.vy))):
        bounds=[(r.bounds[axis],r.bounds[axis+2]) for r in regions]
        forward=[Point(position,velocity)]
        for low,high in bounds[1:]:
            following=advance_axis(forward[-1],model.dt,model.inputs.lower[axis],model.inputs.upper[axis])
            following=convex_intersection(following,box(low,model.states.velocity_lower[axis],high,model.states.velocity_upper[axis]))
            if following.is_empty:return None,{'feasible':False,'reason':'No dynamics-compatible forward corridor'}
            forward.append(following)
        # The nonempty forward terminal already witnesses the singleton root.
        # Re-intersecting that point with inverse floating-point transforms can
        # falsely delete it by a few ulps; its exact position is never revised.
        for k in range(len(forward)-2,0,-1):
            forward[k]=convex_intersection(forward[k],predecessor_axis(forward[k+1],model.dt,model.inputs.lower[axis],model.inputs.upper[axis]))
            if forward[k].is_empty:return None,{'feasible':False,'reason':'No dynamics-compatible backward corridor'}
        axes.append(forward)
    revised=[];tightened=0
    for k,original in enumerate(regions):
        x,y=axes[0][k].bounds,axes[1][k].bounds
        if k==0:region=original
        else:
            # Outward numerical guard preserves every exact original feasible
            # point; never expand beyond the original layer bounds.
            a,b,c,d=original.bounds
            region=box(max(a,x[0]-1e-9),max(b,y[0]-1e-9),min(c,x[2]+1e-9),min(d,y[2]+1e-9))
        tightened+=not region.equals(original);revised.append(region)
    return revised,{'feasible':True,'tightened_layers':tightened,
                    'method':'exact axial forward-backward convex propagation',
                    'bounds':[list(r.bounds) for r in revised]}


def optimize_trajectory(initial,regions,model,weights,restrictions=(),allowed=None,terminal=None,
                        revise=True,solver='hybrid',segment_checker='legacy'):
    from .safety import checker_for
    check_segment=checker_for(segment_checker)
    count=len(regions)
    if count<2:return TrajectoryResult(False,[],np.empty((0,2)),None,None,'No temporal corridor')
    if not model.states.contains(initial):return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Initial state outside speed bounds')
    reference_regions=regions
    revision={'enabled':False}
    if revise:
        regions,revision=revise_corridor(initial,regions,model)
        revision['enabled']=True
        if regions is None:return TrajectoryResult(False,[],np.empty((0,2)),None,None,
            'No common continuous dynamics witness: '+revision['reason'],{'revision':revision})
    # Eliminate equality-constrained state variables exactly. Controls are the
    # only decision variables, z_k = A^k z0 + sum A^(k-1-j) B u_j.
    # This is the same joint-dynamics QP with a much smaller dense SQP system.
    effect,free_matrix=_state_effects(count,model.dt);free=free_matrix@initial.vector()
    lower=np.empty(4*count);upper=np.empty(4*count)
    for k,region in enumerate(regions):
        a,b,c,d=region.bounds
        lower[4*k:4*k+4]=[a,model.states.velocity_lower[0],b,model.states.velocity_lower[1]]
        upper[4*k:4*k+4]=[c,model.states.velocity_upper[0],d,model.states.velocity_upper[1]]
    if not regions[0].covers(Point(initial.x,initial.y)):
        return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Initial state outside corridor')
    if terminal is not None:
        if not regions[-1].covers(Point(terminal.x,terminal.y)) or not model.states.contains(terminal):
            return TrajectoryResult(False,[],np.empty((0,2)),None,None,'Terminal state outside corridor/bounds')
        lower[-4:]=upper[-4:]=terminal.vector()
    lo=lower[4:]-free[4:];hi=upper[4:]-free[4:];constraints=effect[4:]
    fixed=np.abs(hi-lo)<1e-12
    bounds=list(zip(model.inputs.lower,model.inputs.upper))*(count-1)
    feasible=linprog(np.zeros(effect.shape[1]),A_ub=np.vstack([constraints[~fixed],-constraints[~fixed]]),
        b_ub=np.r_[hi[~fixed],-lo[~fixed]],A_eq=constraints[fixed] if fixed.any() else None,
        b_eq=lo[fixed] if fixed.any() else None,bounds=bounds,method='highs',
        options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
    if not feasible.success:return TrajectoryResult(False,[],np.empty((0,2)),None,None,'No common continuous dynamics witness: '+feasible.message)
    # Longitudinal and lateral dynamics/constraints are separable. Eq. 29
    # depends only on x, so do not give SQP unpenalized lateral variables.
    X=effect[::4,::2];free_x=free[::4]
    D2=np.diff(X,n=2,axis=0)/model.dt**2;D3=np.diff(X,n=3,axis=0)/model.dt**3
    c2=np.diff(free_x,n=2)/model.dt**2;c3=np.diff(free_x,n=3)/model.dt**3
    reference=np.array([r.centroid.x for r in reference_regions]);deviation=free_x-reference
    H=weights.acceleration*(D2.T@D2)+weights.jerk*(D3.T@D3)+weights.reference_coefficient*(X.T@X)
    linear=weights.acceleration*D2.T@c2+weights.jerk*D3.T@c3+weights.reference_coefficient*X.T@deviation
    constant=_objective_terms(c2,c3,deviation,weights)
    objective=lambda u:_objective_terms(D2@u+c2,D3@u+c3,X@u+deviation,weights)
    longitudinal_rows=np.array([i for i in range(4,4*count) if i%4 in (0,1)])
    ax,diagnostics=solve_quadratic(H,linear,effect[longitudinal_rows,::2],
        lower[longitudinal_rows]-free[longitudinal_rows],upper[longitudinal_rows]-free[longitudinal_rows],
        [(model.inputs.lower[0],model.inputs.upper[0])]*(count-1),feasible.x[::2],mode=solver,constant=constant)
    diagnostics['revision']=revision
    diagnostics['lp_feasible']=True
    diagnostics['initial_guess']=feasible.x.tolist()
    if ax is None:
        return TrajectoryResult(False,[],np.empty((0,2)),None,None,
            'Quadratic optimality verification failed: '+diagnostics['termination'],diagnostics)
    u=feasible.x.copy();u[::2]=ax
    # Eq. 29 constrains only longitudinal positions. Choose the closest lateral
    # corridor centres among its nonunique minimizers in a separate QP. The
    # separable point-mass dynamics let us keep every longitudinal control and
    # the primary objective exactly unchanged. This tie-break is an explicit
    # engineering choice, not a lateral objective specified by the paper.
    lateral_rows=np.array([i for i in range(4,4*count) if i%4 in (2,3)])
    lateral_matrix=effect[lateral_rows,1::2]
    lateral_lo=lower[lateral_rows]-free[lateral_rows]
    lateral_hi=upper[lateral_rows]-free[lateral_rows]
    Y=effect[2::4,1::2]
    offset=free[2::4]-np.array([r.centroid.y for r in reference_regions])
    zero_candidate=np.linalg.lstsq(Y,-offset,rcond=None)[0]
    zero_cost=float(np.sum((Y@zero_candidate+offset)**2))
    if (zero_cost<1e-12 and np.all(zero_candidate>=model.inputs.lower[1]) and np.all(zero_candidate<=model.inputs.upper[1])
        and np.all(lateral_matrix@zero_candidate>=lateral_lo-1e-10)
        and np.all(lateral_matrix@zero_candidate<=lateral_hi+1e-10)):
        # Nonnegative squared error has a known lower bound of zero. QR/SVD
        # on Y avoids ill-conditioned normal equations and spurious lateral
        # velocity oscillations in an already feasible centerline solution.
        lateral=zero_candidate
        lateral_diagnostics={'solver':'zero-error least-squares tie-break','certified':True,
                             'optimality_gap_upper_bound':zero_cost}
    else:
        lateral,lateral_diagnostics=solve_quadratic(Y.T@Y,Y.T@offset,lateral_matrix,lateral_lo,lateral_hi,
            [(model.inputs.lower[1],model.inputs.upper[1])]*(count-1),u[1::2],mode=solver,constant=float(offset@offset))
    diagnostics['lateral_tiebreak']=lateral_diagnostics
    if lateral is not None:
        candidate=u.copy();candidate[1::2]=lateral
        candidate_z=free+effect@candidate
        candidate_states=[PointState.from_vector(candidate_z[k*4:k*4+4],initial.time+k*model.dt) for k in range(count)]
        if (np.all(candidate_z[4:]>=lower[4:]-1e-8) and np.all(candidate_z[4:]<=upper[4:]+1e-8)
            and all(check_segment(s,c,model.dt,restrictions,allowed) for s,c in zip(candidate_states,candidate.reshape(-1,2)))):
            u=candidate
    z=free+effect@u
    residual=max(float(np.max(lower[4:]-z[4:])),float(np.max(z[4:]-upper[4:])),0.)
    states=[PointState.from_vector(z[k*4:k*4+4],initial.time+k*model.dt) for k in range(count)]
    controls=u.reshape(-1,2)
    for a,b,control in zip(states,states[1:],controls):
        residual=max(residual,float(np.max(np.abs(b.vector()-model.A@a.vector()-model.B@control))))
    input_valid=all(model.inputs.contains(control) for control in controls)
    region_valid=all(r.buffer(1e-8).covers(Point(s.x,s.y)) for r,s in zip(regions,states))
    bad_segments=[k for k,(s,control) in enumerate(zip(states,controls)) if not check_segment(s,control,model.dt,restrictions,allowed)]
    diagnostics['validation']={'input_bounds':input_valid,'region_membership':region_valid,
        'segment_checker':segment_checker,
        'geometry_scope':'floating event partition' if segment_checker=='legacy' else 'conservative interval envelopes',
        'failed_segments':bad_segments,'max_input_violation':max(0.,float(np.max(np.array(model.inputs.lower)-controls)),
                                                                 float(np.max(controls-np.array(model.inputs.upper))))}
    if bad_segments:
        diagnostics['validation']['failed_sources']={str(k):[
            r.source for r in restrictions if not check_segment(states[k],controls[k],model.dt,[r])]
            +(['road boundary'] if not check_segment(states[k],controls[k],model.dt,[],allowed) else [])
            for k in bad_segments}
    valid=bool(diagnostics['certified'] and residual<1e-7 and input_valid and region_valid and not bad_segments)
    return TrajectoryResult(valid,states if valid else [],controls if valid else np.empty((0,2)),
                            objective(ax) if valid else None,residual,
                            'Quadratic optimum certified. Geometry check uses '+diagnostics['validation']['geometry_scope'] if valid else 'Quadratic solution failed geometry/input validation',diagnostics)
