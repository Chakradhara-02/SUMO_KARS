"""Differential regressions for math-preserving graph and layer optimizations."""
import networkx as nx
import numpy as np
import pytest
from shapely.geometry import box,Point,LineString
from shapely.ops import unary_union
from kars.research.adjustment import ordered_induced_copy
from kars.research.reachability import SubReachableSet
from kars.research.search import layer_regions,dynamic_programming
from kars.research.costs import CostWeights,merge_subcorridor
from kars.research.corridors import drivable_areas


@pytest.mark.parametrize('selected',[[],[1,7],[1,7,20,3],list(range(30))])
def test_induced_copy_preserves_networkx_order_attributes_and_copy_semantics(selected):
    g=nx.DiGraph();g.graph.update(horizon=1,metadata=['shared'])
    g.add_nodes_from((n,{'mutable':[n],'label':str(n)}) for n in reversed(range(30)))
    g.add_edges_from((a,b,{'weight':a+b,'mutable':[a,b]}) for a in g for b in g if (a+b)%7==0)
    expected=g.subgraph(set(selected)).copy();actual=ordered_induced_copy(g,set(selected))
    assert list(actual)==list(expected) and list(actual.edges)==list(expected.edges)
    assert dict(actual.nodes(data=True))==dict(expected.nodes(data=True))
    assert list(actual.edges(data=True))==list(expected.edges(data=True)) and actual.graph==expected.graph
    assert actual.graph is not g.graph and actual.graph['metadata'] is g.graph['metadata']
    if actual:
        node=next(iter(actual));actual.nodes[node]['label']='changed';assert g.nodes[node]['label']!=actual.nodes[node]['label']
    if actual.edges:
        a,b=next(iter(actual.edges));actual.edges[a,b]['weight']=-1;assert g.edges[a,b]['weight']!=-1
        assert actual.edges[a,b]['mutable'] is g.edges[a,b]['mutable']


def interleaved_graph(degenerate=False):
    g=nx.DiGraph();g.graph.update(root=(0,0,0),horizon=2)
    # Intentionally interleave layers and reverse spatial ordering.
    for k,i in [(2,1),(0,0),(1,1),(2,0),(1,0)]:
        shape=Point(0,0) if k==0 else box(i-.5,0,i+.5,1)
        g.add_node((k,i,0),layer=k,time=k,cell=SubReachableSet(k,(i,0),shape,Point(0,0) if k==0 or degenerate else box(0,0,1,1)))
    g.add_edges_from([((0,0,0),(1,1,0)),((0,0,0),(1,0,0)),((1,1,0),(2,1,0)),((1,0,0),(2,0,0))])
    return g


@pytest.mark.parametrize('degenerate',[False,True])
def test_layer_grouping_preserves_union_bytes_membership_and_dp_ties(degenerate):
    g=interleaved_graph(degenerate);regions=layer_regions(g)
    for k in range(3):
        expected=unary_union([g.nodes[n]['cell'].position for n in g if g.nodes[n]['layer']==k])
        assert regions[k].wkb==expected.wkb
    areas=drivable_areas(g)
    assert set().union(*(set(d['area'].members) for _,d in areas.nodes(data=True)))==set(g)
    weights=CostWeights(0,0,0);center=LineString([(-10,0),(10,0)])
    expected=dynamic_programming(g.subgraph(set(g)).copy(),weights,center,regions)
    actual=dynamic_programming(ordered_induced_copy(g,set(g)),weights,center,regions)
    assert actual.chain==expected.chain and actual.values==expected.values
    assert actual.cost==expected.cost
    merged=merge_subcorridor(g,actual.chain,actual.values,.25)
    assert [x['step'] for x in merged]==[0,1,2]
    if degenerate:
        assert all(part['geometry'].wkb==g.nodes[node]['cell'].position.wkb for part,node in zip(merged,actual.chain))
    else:
        assert merged[1]['geometry'].equals(regions[1]) and merged[2]['geometry'].equals(regions[2])
