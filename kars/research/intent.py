"""Reconstructed V2V braking intent; not an author-specified message protocol.

Hold measured velocity until onset, apply the broadcast deceleration for its
declared duration (never reverse), then hold the resulting velocity. Future
recovery acceleration is unknown. The plant still executes the same SUMO
event in the broadcast and no-broadcast runs.
"""
import math


def braking_pose(state,time,onset,deceleration,duration):
    delta=time-state.time
    if delta<0:return state.x+state.vx*delta,state.y+state.vy*delta,state.vx,state.vy,0.,0.
    start=max(0.,onset-state.time)
    available=max(0.,onset+duration-max(onset,state.time))
    brake=min(available,state.vx/deceleration)
    free=min(delta,start);elapsed=min(max(0.,delta-start),brake)
    after=max(0.,delta-start-brake)
    velocity=max(0.,state.vx-deceleration*elapsed)
    x=state.x+state.vx*free+state.vx*elapsed-.5*deceleration*elapsed**2+velocity*after
    acceleration=-deceleration if start<=delta<start+brake and velocity>0 else 0.
    return x,state.y+state.vy*delta,velocity,state.vy,acceleration,0.


def braking_intervals(state,horizon,dt,onset,deceleration,duration):
    if not all(math.isfinite(v) for v in (onset,deceleration,duration)) or deceleration<=0 or duration<=0:
        raise ValueError('Finite positive braking deceleration/duration required')
    boundaries={state.time+(k-.5)*dt for k in range(horizon+2)}
    begin,end=min(boundaries),max(boundaries)
    stop=max(onset,state.time)+state.vx/deceleration
    boundaries.update(t for t in (state.time,onset,onset+duration,stop) if begin<t<end)
    ordered=sorted(boundaries)
    return [(left,right,braking_pose(state,left,onset,deceleration,duration))
            for left,right in zip(ordered,ordered[1:]) if right-left>1e-12]
