import networkx as nx
import pytest
from shapely.geometry import box,LineString
from kars.research.reachability import SubReachableSet
from kars.research.costs import CostWeights,cost_terms,subcorridor_cost,merge_subcorridor


def test_equation27_terms_against_hand_calculation():
    parent=SubReachableSet(0,(0,0),box(0,3,1,5),box(0,-1,1,1))
    cell=SubReachableSet(1,(0,0),box(1,4,3,6),box(2,-1,4,1))
    road=LineString([(-10,0),(100,0)]);whole=box(0,0,8,8)
    assert cost_terms(parent,cell,whole,road)==pytest.approx((3,.25,1))
    assert subcorridor_cost(parent,cell,whole,road,CostWeights(2,4,3))==pytest.approx(10)


def test_merging_obeys_threshold_adjacency_and_rectangle_geometry():
    graph=nx.DiGraph()
    for n,(x,y) in enumerate([(0,0),(1,0),(1,1),(5,0)]):
        graph.add_node(n,layer=1,cell=SubReachableSet(1,(x,y),box(x,0,x+1,1),box(y,0,y+1,1)))
    merged=merge_subcorridor(graph,[0],{0:1,1:1.1,2:1.1,3:1.1},.2)[0]
    assert merged['members']=={0,1}  # L-shaped and disconnected additions rejected.
    assert merged['geometry'].area==2
    assert merge_subcorridor(graph,[0],{0:1,1:1.1},.05)[0]['members']=={0}


def test_unknown_numerical_parameters_are_not_silently_assumed():
    with pytest.raises(TypeError):CostWeights()
    with pytest.raises(ValueError):CostWeights(-1,1,1)
    with pytest.raises(ValueError):merge_subcorridor(nx.DiGraph(),[],{},-1)
