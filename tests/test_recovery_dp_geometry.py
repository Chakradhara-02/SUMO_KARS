"""Preserve exact alternatives at the continuous-witness DP intersection."""
from pathlib import Path
from types import SimpleNamespace
import json,math,pickle
import networkx as nx
from shapely import from_wkt
from shapely.geometry import Point,MultiPoint,LineString,box,GeometryCollection
from kars.research import search
from kars.research.costs import CostWeights
from kars.research.dynamics import PointMassModel
from kars.research.reachability import axial_parts,advance_axis,SubReachableSet

FIXTURES=Path(__file__).parent/'fixtures/witness_dp'


def test_captured_boundary_fragment_is_preserved_without_hull_or_epsilon():
    captured=json.loads((FIXTURES/'seed10002_geometry.json').read_text())
    geometry=from_wkt(captured['wkt']);parts=axial_parts(geometry)
    assert [g.wkb for g in parts]==[g.wkb for g in geometry.geoms]
    assert parts[0].geom_type=='LineString' and parts[0].length==8.881784197001252e-16
    nested=GeometryCollection([GeometryCollection([Point(0,0),Point(10,0)]),box(1,1,2,2)])
    assert [p.wkb for p in axial_parts(nested)]==[Point(0,0).wkb,Point(10,0).wkb,box(1,1,2,2).wkb]


def test_saved_native_graph_has_a_continuously_compatible_dp_chain():
    # This trusted repository fixture is the actual failing DP input, not a
    # simplified graph. No raw NGSIM file or absolute user path is required.
    saved=pickle.loads((FIXTURES/'seed10002.pkl').read_bytes())
    args={k:saved[k] for k in ('graph','model','weights','road_center','reference_regions','max_labels')}
    result=search.witness_dynamic_programming(**args)
    graph=saved['graph'];model=saved['model']
    assert len(result.chain)==graph.graph['horizon']+1==31
    assert result.chain[0]==graph.graph['root'] and math.isfinite(result.cost)
    assert all(graph.has_edge(a,b) for a,b in zip(result.chain,result.chain[1:]))
    # Independently propagate the full set of prefix alternatives for the
    # chosen chain. No union is replaced by its hull, and no fragment is dropped.
    for axis,attribute in enumerate(('longitudinal','lateral')):
        alternatives=axial_parts(getattr(graph.nodes[result.chain[0]]['cell'],attribute))
        for node in result.chain[1:]:
            target=getattr(graph.nodes[node]['cell'],attribute);following=[]
            for part in alternatives:
                image=advance_axis(part,model.dt,model.inputs.lower[axis],model.inputs.upper[axis])
                for piece in axial_parts(image.intersection(target)):
                    if not any(p.covers(piece) for p in following):
                        following=[p for p in following if not piece.covers(p)]+[piece]
            assert following,'Selected chain lost its continuous prefix'
            alternatives=following


def test_disconnected_prefixes_cannot_bridge_an_unreachable_gap(monkeypatch):
    graph=nx.DiGraph();graph.graph.update(root=0,horizon=2)
    for k,x in enumerate((Point(0,1),box(-11,0,11,2),Point(0,1))):
        graph.add_node(k,layer=k,cell=SubReachableSet(k,(0,0),x,box(-1,-1,1,1)))
    graph.add_edges_from([(0,1),(1,2)])
    original=search.advance_axis;calls=[]
    def captured_intersection(geometry,*args):
        calls.append(geometry)
        if len(calls)==1:
            return SimpleNamespace(intersection=lambda target:MultiPoint([(-10,1),(10,1)]))
        return original(geometry,*args)
    monkeypatch.setattr(search,'advance_axis',captured_intersection)
    result=search.witness_dynamic_programming(graph,PointMassModel(.1),CostWeights(1,1,1),LineString([(-20,0),(20,0)]))
    assert result.chain==[] and all(g.geom_type in ('Polygon','LineString','Point') for g in calls)

