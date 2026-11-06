"""Optional interval enclosure check for piecewise quadratic point motion.

False includes unsafe and unresolved cases. True certifies separation from the
expanded rectangular envelopes used here, subject to finite IEEE arithmetic
and the geometry bounding boxes. This is a conservative reconstruction.
"""
import math
from shapely.geometry import box


def _out(lo,hi):
    return math.nextafter(lo,-math.inf),math.nextafter(hi,math.inf)


def _add(a,b):
    return _out(a[0]+b[0],a[1]+b[1])


def _neg(a):
    return -a[1],-a[0]


def _mul(a,b):
    products=[x*y for x in a for y in b]
    return _out(min(products),max(products))


def _value(x):
    return float(x),float(x)


def _polynomial(p,v,a,t):
    return _add(p,_mul(t,_add(v,_mul(_value(.5),_mul(a,t)))))


def conservative_segment_valid(state,control,dt,restrictions,allowed=None,*,space_margin=1e-9,max_depth=28):
    """Bound all times using outward interval arithmetic; unresolved means False.

    Spatial rules use expanded bounding boxes, including polygon holes. Time
    windows are closed conservatively at the upper endpoint. Speed intervals
    use their nominal endpoints without the legacy checker's 1e-8 loophole.
    Allowed geometry must be a rectangle. Rotating bodies and nonlinear
    predictions are outside the supported model.
    """
    values=[state.x,state.y,state.vx,state.vy,state.time,dt,*control,space_margin]
    if not all(math.isfinite(float(x)) for x in values) or dt<=0 or space_margin<0:
        return False
    if allowed is not None and (allowed.is_empty or not allowed.equals(allowed.envelope)):
        return False
    position=[_value(state.x),_value(state.y)]
    velocity=[_value(state.vx),_value(state.vy)]
    acceleration=list(map(_value,control))
    if allowed is not None:
        bounds=allowed.bounds
        pending=[(0.,dt,0)]
        while pending:
            lo,hi,depth=pending.pop()
            coords=[_polynomial(p,v,a,(lo,hi)) for p,v,a in zip(position,velocity,acceleration)]
            envelope=box(coords[0][0],coords[1][0],coords[0][1],coords[1][1])
            if allowed.covers(envelope):continue
            if depth>=max_depth:return False
            mid=(lo+hi)/2
            if not (lo<mid<hi):return False
            # An endpoint outside is already a witnessed failure.
            for t in (lo,mid,hi):
                x=state.x+state.vx*t+.5*control[0]*t*t
                y=state.y+state.vy*t+.5*control[1]*t*t
                if not (bounds[0]<=x<=bounds[2] and bounds[1]<=y<=bounds[3]):return False
            pending.extend(((lo,mid,depth+1),(mid,hi,depth+1)))
    for restriction in restrictions:
        lo,hi=0.,dt
        if restriction.active is not None:
            begin,end=restriction.active
            lo=max(lo,math.nextafter(begin-state.time,-math.inf))
            hi=min(hi,math.nextafter(end-state.time,math.inf))
            if hi<lo:continue
        bounds=restriction.region.bounds
        if len(bounds)!=4 or not all(math.isfinite(x) for x in bounds):return False
        forbidden=(bounds[0]-space_margin,bounds[1]-space_margin,bounds[2]+space_margin,bounds[3]+space_margin)
        motion=restriction.motion or (0.,0.)
        actor_acc=restriction.acceleration or (0.,0.)
        delta=_add(_value(state.time),_neg(_value(restriction.reference_time)))
        relative_p=[];relative_v=[];relative_a=[]
        for p,v,a,m,b in zip(position,velocity,acceleration,motion,actor_acc):
            relative_p.append(_add(p,_neg(_polynomial(_value(0),_value(m),_value(b),delta))))
            relative_v.append(_add(v,_neg(_add(_value(m),_mul(_value(b),delta)))))
            relative_a.append(_add(a,_neg(_value(b))))
        pending=[(lo,hi,0)]
        visited=0
        while pending:
            left,right,depth=pending.pop();visited+=1
            if visited>8192:return False
            interval=(left,right)
            if restriction.prohibited_velocity:
                speed=_add(velocity[0],_mul(acceleration[0],interval))
                low,high=restriction.prohibited_velocity
                if speed[1]<=low or speed[0]>=high:continue
            coords=[_polynomial(p,v,a,interval) for p,v,a in zip(relative_p,relative_v,relative_a)]
            if (coords[0][1]<forbidden[0] or coords[0][0]>forbidden[2]
                    or coords[1][1]<forbidden[1] or coords[1][0]>forbidden[3]):continue
            if depth>=max_depth:return False
            midpoint=(left+right)/2
            if not (left<midpoint<right):return False
            t=midpoint;delta_mid=state.time+t-restriction.reference_time
            x=state.x+state.vx*t+.5*control[0]*t*t-motion[0]*delta_mid-.5*actor_acc[0]*delta_mid**2
            y=state.y+state.vy*t+.5*control[1]*t*t-motion[1]*delta_mid-.5*actor_acc[1]*delta_mid**2
            speed=state.vx+control[0]*t
            speed_blocked=(not restriction.prohibited_velocity or restriction.prohibited_velocity[0]<speed<restriction.prohibited_velocity[1])
            if speed_blocked and forbidden[0]<=x<=forbidden[2] and forbidden[1]<=y<=forbidden[3]:
                return False
            pending.extend(((left,midpoint,depth+1),(midpoint,right,depth+1)))
    return True


def checker_for(name):
    if name=="conservative":return conservative_segment_valid
    if name=="legacy":
        from .trajectory import segment_valid
        return segment_valid
    raise ValueError("Unknown segment checker")
