import networkx as nx
import pytest
from shapely.geometry import box,Point,LineString
from kars.research.costs import CostWeights,subcorridor_cost
from kars.research.reachability import SubReachableSet
from kars.research.search import dynamic_programming,layer_regions


def graph_fixture():
    g=nx.DiGraph();g.graph.update(root=0,horizon=3)
    g.add_node(0,layer=0,cell=SubReachableSet(0,(0,0),Point(0,4),Point(0,0)))
    for k,nodes in [(1,[1,2]),(2,[3,4]),(3,[5,6])]:
        for i,n in enumerate(nodes):g.add_node(n,layer=k,cell=SubReachableSet(k,(k,i),box(k*2,3+i,k*2+1,5+i),box(i,0,i+1,1)))
    g.add_edges_from([(0,1),(0,2),(1,3),(1,4),(2,3),(2,4),(3,5),(3,6),(4,5),(4,6)])
    return g


@pytest.mark.parametrize('weights',[CostWeights(1,1,1),CostWeights(0,2,3),CostWeights(5,0,.1)])
def test_eq28_optimality_against_exhaustive_feasible_chain_enumeration(weights):
    g=graph_fixture();road=LineString([(-10,0),(100,0)]);regions=layer_regions(g)
    all_paths=[p for end in [5,6] for p in nx.all_simple_paths(g,0,end)]
    def total(path):return sum(subcorridor_cost(g.nodes[a]['cell'],g.nodes[b]['cell'],regions[g.nodes[b]['layer']],road,weights) for a,b in zip(path,path[1:]))
    result=dynamic_programming(g,weights,road)
    assert result.cost==pytest.approx(min(total(p) for p in all_paths))
    assert result.cost==pytest.approx(total(result.chain))
    assert len(result.chain)==4 and result.chain[0]==0


def test_disconnected_terminals_and_invalid_transitions_are_not_accepted():
    g=graph_fixture();g.remove_edges_from([(3,5),(3,6),(4,5),(4,6)])
    assert not dynamic_programming(g,CostWeights(1,1,1),LineString([(0,0),(10,0)])).chain
    g.add_edge(0,5)
    with pytest.raises(ValueError,match='skips'):dynamic_programming(g,CostWeights(1,1,1),LineString([(0,0),(10,0)]))
