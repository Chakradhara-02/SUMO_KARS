"""Eq. 28 minimum-cost chain on a viable geometric sub-RS temporal DAG."""
from dataclasses import dataclass
import math
import networkx as nx
from shapely.ops import unary_union
from .costs import center_velocity


@dataclass
class SearchResult:
    chain: list
    cost: float
    values: dict


def layer_regions(graph):
    return {k:unary_union([graph.nodes[n]['cell'].position for n in graph if graph.nodes[n]['layer']==k])
            for k in range(graph.graph['horizon']+1)}


def dynamic_programming(graph,weights,road_center,reference_regions=None):
    root=graph.graph['root'];horizon=graph.graph['horizon']
    if root not in graph:return SearchResult([],math.inf,{})
    if not nx.is_directed_acyclic_graph(graph):raise ValueError('Sub-RS transitions must be acyclic')
    for a,b in graph.edges:
        if graph.nodes[b]['layer']!=graph.nodes[a]['layer']+1:raise ValueError('Transition skips a planning layer')
    regions=reference_regions if reference_regions is not None else layer_regions(graph)
    base={};velocity={}
    for node in graph:
        cell=graph.nodes[node]['cell'];region=cell.position
        total=regions[cell.step].bounds[2]-regions[cell.step].bounds[0]
        ratio=(region.bounds[2]-region.bounds[0])/total if total>1e-12 else 0.
        base[node]=weights.center*region.centroid.distance(road_center)+weights.extent*ratio
        velocity[node]=center_velocity(cell)
    value={root:0.};parent={}
    for node in nx.topological_sort(graph):
        if node not in value:continue
        for child in graph.successors(node):
            dv=velocity[child]-velocity[node]
            cost=base[child]+weights.velocity*math.hypot(dv[0],dv[1])
            if not math.isfinite(cost):raise ValueError('Non-finite sub-corridor cost')
            trial=value[node]+cost
            if trial<value.get(child,math.inf):value[child]=trial;parent[child]=node
    terminals=[n for n in value if graph.nodes[n]['layer']==horizon]
    if not terminals:return SearchResult([],math.inf,value)
    end=min(terminals,key=lambda n:value[n]);chain=[end]
    while chain[-1]!=root:chain.append(parent[chain[-1]])
    chain.reverse()
    return SearchResult(chain,value[end],value)
