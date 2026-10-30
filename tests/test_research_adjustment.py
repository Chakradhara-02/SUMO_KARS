from dataclasses import replace
import networkx as nx
import numpy as np
import pytest
from shapely.geometry import box,Point
from kars.research.dynamics import PointMassModel,PointState
from kars.research.reachability import OfflineReachability,SubReachableSet
from kars.research.knowledge import Restriction
from kars.research.adjustment import forbidden,adjust_reachable_set,assert_terminal_viability,KINDS


@pytest.mark.parametrize('kind',KINDS)
def test_each_geometric_prohibited_set_and_open_speed_boundary(kind):
    cell=SubReachableSet(1,(0,0),box(1,7,2,8),box(-1,-.2,1,.2))
    restriction=Restriction(kind,box(1.5,-.5,3,.5),'test',(6,float('inf')),(1,2))
    assert forbidden(cell,1.5,restriction)
    assert not forbidden(cell,1.5,replace(restriction,region=box(10,10,11,11)))
    if 'temporal' in kind:
        assert not forbidden(cell,2,restriction)
        assert not forbidden(cell,.9,restriction)
    if kind.endswith('speed'):
        assert not forbidden(cell,1.5,replace(restriction,prohibited_velocity=(8,float('inf'))))


def fixture():
    m=PointMassModel(.5);return OfflineReachability.build(m,5,.5).project(PointState(0,4,0,0),m.states)


@pytest.mark.parametrize('scenario',['static','semi_dynamic','dynamic'])
def test_every_retained_node_has_initial_and_terminal_continuation(scenario):
    raw=fixture()
    restriction=Restriction('spatial' if scenario=='static' else 'spatial_temporal',
        box(3,-10,4,-.2),'block',active=(1,2) if scenario!='static' else None)
    result=adjust_reachable_set(raw,[restriction],box(-10,-4,100,4))
    assert not result.failure
    assert_terminal_viability(result)
    assert all(mask.dtype==bool for mask in result.viable)


def test_backward_pass_removes_the_forward_reachable_dead_end():
    raw=nx.DiGraph();raw.graph.update(root=0,horizon=3)
    for node,layer in [(0,0),(1,1),(2,1),(3,2),(4,2),(5,3)]:
        raw.add_node(node,layer=layer,time=layer,cell=SubReachableSet(layer,(0,0),Point(layer,1),Point(0,0)))
    raw.add_edges_from([(0,1),(0,2),(1,3),(2,4),(3,5)])
    result=adjust_reachable_set(raw,[])
    assert list(result.forward[1])==[True,True]
    assert set(result.graph)=={0,1,3,5}
    assert_terminal_viability(result)


def test_boolean_matrix_forward_recursion_matches_independent_path_enumeration():
    raw=fixture();result=adjust_reachable_set(raw,[])
    reachable=nx.descendants(raw,raw.graph['root'])|{raw.graph['root']}
    for layer,mask in zip(result.layers,result.forward):
        assert [n for n,b in zip(layer,mask) if b]==[n for n in layer if n in reachable]


def test_empty_final_set_reports_failure_and_retains_no_false_viable_nodes():
    result=adjust_reachable_set(fixture(),[Restriction('spatial',box(-100,-100,100,100),'blocked')])
    assert result.failure and len(result.graph)==0
    assert not any(mask.any() for mask in result.viable)


def test_four_boolean_constraint_masks_are_combined_by_or():
    raw=fixture();restrictions=[Restriction(kind,box(2,-5,4,5),kind,(3,float('inf')),(.5,2)) for kind in KINDS]
    result=adjust_reachable_set(raw,restrictions)
    for signals in result.prohibited:assert set(signals)==set(KINDS)
    assert any(signals['spatial_speed'].any() for signals in result.prohibited)
