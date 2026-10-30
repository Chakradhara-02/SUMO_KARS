import networkx as nx
import pytest
import numpy as np
from scipy.optimize import linprog
from shapely.geometry import box,Point,LineString
from kars.research.costs import CostWeights,subcorridor_cost
from kars.research.reachability import SubReachableSet
from kars.research.search import dynamic_programming,layer_regions
from kars.research.search import witness_dynamic_programming
from kars.research.dynamics import PointMassModel
from kars.research.dynamics import PointState
from kars.research.reachability import OfflineReachability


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


def test_continuous_prefix_witness_rejects_spurious_pairwise_transition_chain():
    g=nx.DiGraph();g.graph.update(root=0,horizon=2)
    # First cell contains an unreachable low-speed state enabling the second
    # pairwise link, but no prefix can actually enter it with that velocity.
    cells=[SubReachableSet(0,(0,0),Point(0,4),Point(0,0)),
           SubReachableSet(1,(0,0),box(3,0,5,6),box(-1,-1,1,1)),
           SubReachableSet(2,(0,0),Point(3,0),Point(0,0))]
    for n,c in enumerate(cells):g.add_node(n,layer=n,cell=c)
    g.add_edges_from([(0,1),(1,2)])
    assert dynamic_programming(g,CostWeights(1,1,1),LineString([(0,0),(20,0)])).chain
    assert not witness_dynamic_programming(g,PointMassModel(1),CostWeights(1,1,1),LineString([(0,0),(20,0)])).chain


def test_witness_multitree_optimum_matches_exhaustive_joint_control_lp():
    model=PointMassModel(.5);initial=PointState(0,4,0,0)
    g=OfflineReachability.build(model,2,1).project(initial,model.states)
    road=LineString([(-10,0),(100,0)]);weights=CostWeights(1,2,3);regions=layer_regions(g);feasible_costs=[]
    for end in [n for n in g if g.nodes[n]['layer']==2]:
        for path in nx.all_simple_paths(g,g.graph['root'],end):
            inequalities=[];rhs=[]
            for k,node in enumerate(path[1:],1):
                effect=np.zeros((4,4))
                for j in range(k):effect[:,2*j:2*j+2]=np.linalg.matrix_power(model.A,k-j-1)@model.B
                free=np.linalg.matrix_power(model.A,k)@initial.vector();cell=g.nodes[node]['cell']
                x,y=cell.longitudinal.bounds,cell.lateral.bounds
                lo=np.array([x[0],x[1],y[0],y[1]]);hi=np.array([x[2],x[3],y[2],y[3]])
                inequalities.extend([effect,-effect]);rhs.extend([hi-free,free-lo])
            bounds=list(zip(model.inputs.lower,model.inputs.upper))*2
            check=linprog(np.zeros(4),A_ub=np.vstack(inequalities),b_ub=np.concatenate(rhs),bounds=bounds,method='highs')
            if check.success:feasible_costs.append(sum(subcorridor_cost(g.nodes[a]['cell'],g.nodes[b]['cell'],regions[g.nodes[b]['layer']],road,weights) for a,b in zip(path,path[1:])))
    result=witness_dynamic_programming(g,model,weights,road)
    assert result.chain and result.cost==pytest.approx(min(feasible_costs))
