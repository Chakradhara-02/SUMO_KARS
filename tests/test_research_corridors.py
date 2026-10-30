import networkx as nx
import pytest
from shapely.geometry import box,Point
from kars.research.reachability import SubReachableSet
from kars.research.corridors import connected_unions,DrivableArea,DrivingCorridor,drivable_areas,select_corridor


def test_physical_area_changes_and_partition_does_not_change_score():
    small=DrivingCorridor((DrivableArea(1,0,box(0,0,2,3),frozenset()),))
    large=DrivingCorridor((DrivableArea(1,0,box(0,0,20,3),frozenset()),))
    assert small.score==6 and large.score==60
    split=connected_unions([box(0,0,1,3),box(1,0,2,3)])
    assert len(split)==1 and split[0].area==small.score


def test_disconnected_and_corner_connected_geometric_regions():
    assert len(connected_unions([box(0,0,1,1),box(2,0,3,1)]))==2
    assert len(connected_unions([box(0,0,1,1),box(1,1,2,2)]))==1
    assert len(connected_unions([]))==0


def test_temporal_corridor_area_maximum_matches_exhaustive_enumeration():
    g=nx.DiGraph();g.graph['horizon']=2
    regions={0:(0,Point(0,0)),1:(1,box(0,0,1,1)),2:(1,box(0,2,3,3)),
             3:(2,box(2,0,3,1)),4:(2,box(4,2,6,3))}
    for n,(k,geo) in regions.items():g.add_node(n,layer=k,area=DrivableArea(k,n,geo,frozenset({n})))
    g.add_edges_from([(0,1),(0,2),(1,3),(2,4)])
    corridor=select_corridor(g)
    scores=[sum(g.nodes[n]['area'].area for n in path) for end in [3,4] for path in nx.all_simple_paths(g,0,end)]
    assert corridor.score==max(scores)==5


def test_components_and_memberships_use_geometry_not_terminal_lane():
    g=nx.DiGraph();g.graph.update(horizon=1,root=0)
    for n,cell in [(0,SubReachableSet(0,(0,0),Point(0,1),Point(0,0))),
                   (1,SubReachableSet(1,(1,0),box(1,0,2,2),box(0,0,1,1))),
                   (2,SubReachableSet(1,(1,3),box(1,0,2,2),box(3,0,4,1)))]:
        g.add_node(n,cell=cell,layer=cell.step)
    g.add_edges_from([(0,1),(0,2)])
    areas=drivable_areas(g)
    assert sum(a['layer']==1 for _,a in areas.nodes(data=True))==2
    assert select_corridor(areas).score==1
