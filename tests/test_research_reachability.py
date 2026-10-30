import itertools
import json
import numpy as np
import pytest
from scipy.optimize import linprog
from shapely.geometry import MultiPoint
from shapely.ops import unary_union
from kars.research.dynamics import PointMassModel, PointState, InputBounds, StateBounds
from kars.research.reachability import input_effect, OfflineReachability, OfflineDataUnavailable, vertices, advance_axis


def test_superposition_matches_all_control_corners_independent_reference():
    model=PointMassModel(.2);q=PointState(3,8,2,-.5)
    # Independent recurrence, not model.step or input_effect.
    A=np.array([[1,.2,0,0],[0,1,0,0],[0,0,1,.2],[0,0,0,1]])
    B=np.array([[.02,0],[.2,0],[0,.02],[0,.2]])
    corners=list(itertools.product([-4,2],[-2,2]));direct=[]
    for sequence in itertools.product(corners,repeat=3):
        value=q.vector()
        for u in sequence:value=A@value+B@u
        direct.append(value)
    effect=input_effect(model,3).project(model,q,3)
    directions=np.random.default_rng(15).normal(size=(30,4))
    for d in directions:assert effect.support(d)==pytest.approx(max(np.array(direct)@d),abs=1e-10)


def test_negative_zero_state_velocities_are_preserved_until_online_projection():
    m=PointMassModel(1);offline=OfflineReachability.build(m,2,1)
    assert min(cell.bounds[1] for cell in offline.axes[0][0][1].values())==-4
    graph=offline.project(PointState(0,8,0,0),StateBounds((0,-10),(20,10)))
    assert any(graph.nodes[n]['cell'].longitudinal.bounds[1]==0 for n in graph if n[0]==2)


def test_partition_union_equals_independent_control_corner_hull():
    m=PointMassModel(.5);offline=OfflineReachability.build(m,3,.25)
    for axis in [0,1]:
        points=[]
        for controls in itertools.product([m.inputs.lower[axis],m.inputs.upper[axis]],repeat=3):
            p,v=0.,0.
            for a in controls:p,v=p+v*.5+.5*a*.5**2,v+a*.5
            points.append((p,v))
        expected=MultiPoint(points).convex_hull
        actual=unary_union(list(offline.axes[axis][0][-1].values()))
        assert actual.symmetric_difference(expected).area<1e-10


def transition_lp(source,target,dt,lo,hi):
    # Independent convex-combination feasibility in (p,v,u), not polygon image.
    s,t=vertices(source),vertices(target);ns,nt=len(s),len(t);n=ns+nt+1
    equal=np.zeros((4,n));rhs=np.array([1.,1.,0.,0.])
    equal[0,:ns]=1;equal[1,ns:ns+nt]=1
    equal[2,:ns]=s[:,0]+dt*s[:,1];equal[2,ns:ns+nt]=-t[:,0];equal[2,-1]=dt*dt/2
    equal[3,:ns]=s[:,1];equal[3,ns:ns+nt]=-t[:,1];equal[3,-1]=dt
    return linprog(np.zeros(n),A_eq=equal,b_eq=rhs,bounds=[(0,None)]*(n-1)+[(lo,hi)],method='highs').success


def test_reusable_transition_relation_matches_independent_linear_program():
    m=PointMassModel(.5);offline=OfflineReachability.build(m,3,.5)
    for axis,(layers,links) in enumerate(offline.axes):
        for k,edges in enumerate(links):
            for a,s in layers[k].items():
                for b,t in layers[k+1].items():
                    assert ((a,b) in edges)==transition_lp(s,t,m.dt,m.inputs.lower[axis],m.inputs.upper[axis])


def test_cache_persistence_actual_online_dependency_and_missing_data_failure(tmp_path):
    m=PointMassModel(.2);offline=OfflineReachability.build(m,4,.5);path=tmp_path/'offline.json';offline.save(path)
    restored=OfflineReachability.load(path,m,steps=4,grid=.5)
    initial=PointState(10,8,-4.8,.2,3)
    graph=restored.project(initial,m.states)
    assert len(graph)>4 and graph.number_of_edges()>0 and graph.graph['offline_required']
    assert set(graph.edges)==set(offline.project(initial,m.states).edges)
    payload=json.loads(path.read_text());payload['payload']['axes'][0]['transitions']=[]
    path.write_text(json.dumps(payload))
    with pytest.raises(OfflineDataUnavailable):OfflineReachability.load(path,m)
    with pytest.raises(OfflineDataUnavailable):OfflineReachability.load(tmp_path/'absent.json',m)


def test_projection_preserves_offline_transition_indices_without_state_filtering():
    m=PointMassModel(.3);offline=OfflineReachability.build(m,3,.5)
    first=offline.project(PointState(0,0,0,0));second=offline.project(PointState(10,8,-3,.2))
    assert set(first.edges)==set(second.edges)
    for node in first:
        a,b=first.nodes[node]['cell'],second.nodes[node]['cell'];k=node[0]
        np.testing.assert_allclose(np.array(b.longitudinal.bounds)-a.longitudinal.bounds,[10+k*.3*8,8,10+k*.3*8,8])


def test_cache_rejects_wrong_model_parameters(tmp_path):
    m=PointMassModel(.1);path=tmp_path/'offline.json';OfflineReachability.build(m,2).save(path)
    with pytest.raises(OfflineDataUnavailable):OfflineReachability.load(path,PointMassModel(.2))
    with pytest.raises(OfflineDataUnavailable):OfflineReachability.load(path,m,steps=3)
