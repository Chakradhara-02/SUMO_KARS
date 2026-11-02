import numpy as np
import pytest
from shapely.geometry import Point,box
from scipy.optimize import linprog
from kars.research.dynamics import PointState,PointMassModel,InputBounds,StateBounds
from kars.research.reachability import OfflineReachability
from kars.research.adjustment import adjust_reachable_set
from kars.research.viability import predecessor_axis,refine_continuous_viability
from kars.research.trajectory import revise_corridor


def test_backward_preimage_matches_independent_one_step_controls():
    target=box(3,0,8,6);dt=.5
    previous=predecessor_axis(target,dt,-4,2)
    for x in np.linspace(0,10,9):
        for v in np.linspace(0,8,9):
            B=np.array([dt*dt/2,dt]);free=np.array([x+dt*v,v])
            lp=linprog([0.],A_ub=np.r_[B,-B].reshape(4,1),
                b_ub=np.r_[np.array([8,6])-free,free-np.array([3,0])],bounds=[(-4,2)],method='highs')
            assert previous.buffer(1e-9).covers(Point(x,v))==lp.success


def test_prepass_excludes_retained_state_without_continuation():
    model=PointMassModel(1,InputBounds((-4,0),(2,0)),StateBounds((0,0),(10,0)))
    initial=PointState(0,4,0,0)
    adjusted=adjust_reachable_set(OfflineReachability.build(model,2,1).project(initial,model.states),[],box(-10,-1,8.9,1))
    q=model.step(initial,[2,0])
    assert any(d['layer']==1 and d['cell'].longitudinal.covers(Point(q.x,q.vx)) for _,d in adjusted.graph.nodes(data=True))
    result=refine_continuous_viability(adjusted.graph,model)
    assert result.graph
    assert not any(d['layer']==1 and d['cell'].longitudinal.covers(Point(q.x,q.vx)) for _,d in result.graph.nodes(data=True))
    assert result.tightened_cells>0


def test_corridor_revision_ranges_match_independent_full_horizon_lp():
    model=PointMassModel(.5);initial=PointState(0,4,0,0)
    regions=[Point(0,0),box(0,-1,5,1),box(1,-2,8,2),box(4,-3,7,3)]
    revised,info=revise_corridor(initial,regions,model)
    assert info['feasible'] and info['tightened_layers']>0
    # x_k = 2*k + sum (k-j-.5)*dt²*a_j; independent control LP.
    A=np.array([[(k-j-.5)*.25 if j<k else 0 for j in range(3)] for k in range(1,4)])
    free=np.arange(1,4)*2.
    low=np.array([r.bounds[0] for r in regions[1:]])
    high=np.array([r.bounds[2] for r in regions[1:]])
    V=np.tril(np.ones((3,3)))*.5
    inequalities=np.vstack([A,-A,V,-V])
    rhs=np.r_[high-free,free-low,np.full(3,model.states.velocity_upper[0]-4),np.full(3,4)]
    for k in range(3):
        lo=linprog(A[k],A_ub=inequalities,b_ub=rhs,bounds=[(-4,2)]*3,method='highs')
        hi=linprog(-A[k],A_ub=inequalities,b_ub=rhs,bounds=[(-4,2)]*3,method='highs')
        assert revised[k+1].bounds[0]==pytest.approx(free[k]+lo.fun,abs=1e-8)
        assert revised[k+1].bounds[2]==pytest.approx(free[k]-hi.fun,abs=1e-8)
