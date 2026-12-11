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
    layers=[[] for _ in range(viable.graph['horizon']+1)]
    for n,data in viable.nodes(data=True):layers[data['layer']].append(n)
    for k,nodes in enumerate(layers):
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


def ranked_corridors(areas):
    """Maximal connected root-to-terminal area DAGs, retaining forks (Fig. 5).

    Corridor candidates are weakly connected components after removing nodes
    without an initial or terminal continuation. In a singleton-root scene this
    usually yields one branching corridor. Choosing one chain belongs to the
    subsequent Eq. 28 sub-corridor stage, not Eq. 26. This explicitly declares
    the component interpretation where the paper supplies no grouping algorithm.
    """
    if not nx.is_directed_acyclic_graph(areas):raise ValueError('Temporal areas must be a DAG')
    forward=set();backward=set()
    ordered=list(nx.topological_sort(areas))
    for n in ordered:
        if areas.nodes[n]['layer']==0 or any(p in forward for p in areas.predecessors(n)):
            forward.add(n)
    for n in reversed(ordered):
        if areas.nodes[n]['layer']==areas.graph['horizon'] or any(c in backward for c in areas.successors(n)):
            backward.add(n)
    viable=areas.subgraph(forward & backward)
    candidates=[DrivingCorridor(tuple(areas.nodes[n]['area'] for n in ordered if n in component))
                for component in nx.weakly_connected_components(viable)]
    return sorted(candidates,key=lambda c:-c.score)


def select_corridor(areas):
    candidates=ranked_corridors(areas)
    return candidates[0] if candidates else None
