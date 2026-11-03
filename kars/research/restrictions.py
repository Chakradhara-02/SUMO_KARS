"""Eq. 20-23 geometric prohibited-set predicates."""
from dataclasses import replace
from shapely.affinity import translate
KINDS=('spatial','spatial_speed','spatial_temporal','spatial_temporal_speed')


def restriction_at(restriction,time):
    if restriction.motion is None:return restriction
    delta=time-restriction.reference_time
    if abs(delta)<1e-12:return restriction
    vx,vy=restriction.motion
    ax,ay=restriction.acceleration or (0.,0.)
    return replace(restriction,region=translate(restriction.region,vx*delta+.5*ax*delta**2,vy*delta+.5*ay*delta**2),
                   motion=(vx+ax*delta,vy+ay*delta),reference_time=time)


def forbidden(cell,time,restriction,region_bounds=None):
    if restriction.motion is not None and abs(time-restriction.reference_time)>=1e-12:
        restriction=restriction_at(restriction,time);region_bounds=None
    if restriction.kind not in KINDS:raise ValueError('Unknown restriction category')
    if 'temporal' in restriction.kind:
        if restriction.active is None:raise ValueError('Temporal restriction lacks a prohibited time interval')
        if not restriction.active[0]<=time<restriction.active[1]:return False
    if restriction.kind.endswith('speed'):
        if restriction.prohibited_velocity is None:raise ValueError('Speed restriction lacks a prohibited velocity set')
        lower,upper=restriction.prohibited_velocity
        a,b=cell.velocity_intervals[0]
        # Cap sets have an open lower endpoint: exactly at the cap is legal.
        if not (b>lower+1e-9 and a<upper):return False
    a,b,c,d=cell.position_bounds
    e,f,g,h=restriction.region.bounds if region_bounds is None else region_bounds
    # Strict disjointness only; touching boxes still reach the exact predicate.
    if c<e or g<a or d<f or h<b:return False
    if not cell.position.intersects(restriction.region):return False
    return True

