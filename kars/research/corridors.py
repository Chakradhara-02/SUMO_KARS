"""Section IV-A / Eq. 26: spatial unions, connected areas, temporal corridors."""
from dataclasses import dataclass
import networkx as nx
from shapely.ops import unary_union


@dataclass(frozen=True)
class DrivableArea:
    step: int
    index: int
    geometry: object
    members: frozenset

    @property
    def area(self):return float(self.geometry.area)


@dataclass(frozen=True)
class DrivingCorridor:
    areas: tuple

    @property
    def score(self):return sum(a.area for a in self.areas)

    @property
    def members(self):return frozenset().union(*(a.members for a in self.areas))


def connected_unions(geometries):
    union=unary_union(geometries)
    parts=list(union.geoms) if hasattr(union,'geoms') else [union]
    parts=[p for p in parts if not p.is_empty]
    # GEOS can return separate polygons touching at a point. They are one
    # topological connected component, so preserve that connectivity explicitly.
    adjacency=nx.Graph();adjacency.add_nodes_from(range(len(parts)))
    for i,a in enumerate(parts):
        for j in range(i):
            if a.intersects(parts[j]):adjacency.add_edge(i,j)
    return [unary_union([parts[i] for i in component]) for component in nx.connected_components(adjacency)]


def drivable_areas(viable):
    areas=nx.DiGraph();membership={}
    for k in range(viable.graph['horizon']+1):
        nodes=[n for n in viable if viable.nodes[n]['layer']==k]
        regions=connected_unions([viable.nodes[n]['cell'].position for n in nodes])
        for index,region in enumerate(regions):
            members=frozenset(n for n in nodes if region.covers(viable.nodes[n]['cell'].position))
            identifier=(k,index);area=DrivableArea(k,index,region,members)
            areas.add_node(identifier,area=area,layer=k)
            for n in members:
                if n in membership:raise ValueError('Sub-RS belongs to two disjoint areas')
                membership[n]=identifier
    for a,b in viable.edges:
        if a in membership and b in membership:areas.add_edge(membership[a],membership[b])
    areas.graph.update(horizon=viable.graph['horizon'],cell_graph=viable)
    return areas


def select_corridor(areas):
    """Maximize the Eq. 26 area sum exactly on the temporal component DAG."""
    score={};parent={}
    for n in nx.topological_sort(areas):
        area=areas.nodes[n]['area']
        if area.step==0:score[n]=area.area
        elif any(p in score for p in areas.predecessors(n)):
            p=max((p for p in areas.predecessors(n) if p in score),key=lambda p:score[p])
            score[n]=score[p]+area.area;parent[n]=p
    terminal=[n for n in score if areas.nodes[n]['layer']==areas.graph['horizon']]
    if not terminal:return None
    n=max(terminal,key=lambda n:score[n]);chain=[n]
    while chain[-1] in parent:chain.append(parent[chain[-1]])
    return DrivingCorridor(tuple(areas.nodes[n]['area'] for n in reversed(chain)))
