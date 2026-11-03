'Independent lane-change lookahead with maximal legal grid-held braking.\n\nThis is a feasibility bound/witness, never a SUMO replay or a planner patch.\nMinimum means infimum before the inflated first obstacle, a settled 3 m right\nshift within 3 s, zero initial lateral velocity, and the unchanged input bounds.\n\n\nCommand: python tools/probes/stage2b_minimum.py'
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.optimize import linprog,brentq
from shapely.geometry import box
from tools.probes.stage2b_probes import LENGTH,WIDTH
from kars.research.sumo import settings,model_for
from kars.research.dynamics import PointState
from kars.research.knowledge import Restriction
from kars.research.trajectory import segment_valid


def probe(v,d):
    n=30;dt=.1;velocity=v;ax=[];xs=[0.];vs=[v]
    for _ in range(n):
        a=max(-4.,-velocity/dt);ax.append(a)
        xs.append(xs[-1]+velocity*dt+.5*a*dt*dt);velocity+=a*dt;vs.append(velocity)
    def position(t):
        k=min(int(t/dt),n-1);h=t-k*dt
        return xs[k]+vs[k]*h+.5*ax[k]*h*h
    entry=brentq(lambda t:position(t)-d,0,3) if d<xs[-1] else None
    def effect(t):
        h=np.clip(t-np.arange(n)*dt,0,dt)
        return h*(t-np.arange(n)*dt)-.5*h*h
    P=np.array([effect(k*dt) for k in range(1,n+1)]);V=np.tril(np.ones((n,n)))*dt
    A=[P,-P,V,-V];b=[np.zeros(n),np.full(n,7.5-WIDTH/2),np.zeros(n),np.full(n,3.)]
    if entry is not None:A.append(effect(entry).reshape(1,-1));b.append(np.array([-WIDTH/2-1e-6]))
    result=linprog(np.zeros(n),A_ub=np.vstack(A),b_ub=np.concatenate(b),A_eq=np.vstack([P[-1],V[-1]]),b_eq=[-3,0],bounds=[(-2,2)]*n,
                   method='highs',options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
    if not result.success:return {'feasible':False}
    model=model_for(settings());state=PointState(127-d,v,-10.5,0);states=[state.vector().tolist()];valid=True
    obstacle=Restriction('spatial',box(127,-10.5-WIDTH/2,133+LENGTH,-4.5+WIDTH/2),'inflated first area')
    for a,y in zip(ax,result.x):
        valid &= segment_valid(state,[a,float(y)],dt,[obstacle],box(LENGTH,-18+WIDTH/2,1000,-WIDTH/2))
        state=model.step(state,[a,float(y)]);states.append(state.vector().tolist())
    return {'feasible':True,'continuous_geometry_valid':bool(valid),'entry_time':entry,'ax':ax,'ay':result.x.tolist(),'states':states}


def main():
    rows=[]
    for v in (3.,7.263384,12.):
        low,high=1e-8,v*3
        for _ in range(25):
            mid=(low+high)/2
            if probe(v,mid)['feasible']:high=mid
            else:low=mid
        row={'speed_mps':v,'minimum_distance_m':high,'witness':probe(v,high+1e-5)}
        assert row['witness']['continuous_geometry_valid'];rows.append(row)
        print(v,high,flush=True)
    out=ROOT/'outputs/stage2b_20261103/minimum_braking.json'
    out.write_text(json.dumps({'definition':__doc__,'command':sys.argv,'rows':rows},indent=2))


if __name__=='__main__':main()
