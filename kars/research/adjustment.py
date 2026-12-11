"""Eq. 20-25 with Boolean-semiring propagation and terminal viability."""
from dataclasses import dataclass
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix

from .restrictions import KINDS, forbidden, restriction_at


@dataclass
class Adjustment:
    graph: object
    layers: list
    prohibited: list
    forward: list
    viable: list
    transitions: list
    rejected: dict
    failure: bool


def ordered_induced_copy(graph,nodes):
    """Copy a DiGraph's induced subgraph without per-edge view filters.

    Obtain node order from the original NetworkX view: for small node filters
    NetworkX can iterate the filter set, so using source order instead would
    change DP tie breaking. Attribute dictionaries remain shallow copies,
    exactly like subgraph(...).copy().
    """
    order=list(graph.subgraph(nodes));retained=set(order)
    result=graph.__class__();result.graph.update(graph.graph)
    node_data=graph.nodes;adjacency=graph.adj
    result.add_nodes_from((n,node_data[n].copy()) for n in order)
    result.add_edges_from((a,b,data.copy()) for a in order
                          for b,data in adjacency[a].items() if b in retained)
    return result


def adjust_reachable_set(raw,restrictions,allowed_region=None):
    horizon=raw.graph['horizon'];root=raw.graph['root']
    layers=[[] for _ in range(horizon+1)]
    for node,data in raw.nodes(data=True):layers[data['layer']].append(node)
    layers=[sorted(layer) for layer in layers]
    indices=[{n:i for i,n in enumerate(layer)} for layer in layers]
    prohibited=[];rejected={};transitions=[]
    if any(r.kind not in KINDS for r in restrictions):raise ValueError('Unknown restriction category')
    allowed_bounds=allowed_region.bounds if allowed_region is not None else None
    rectangular=(allowed_region is not None and allowed_region.geom_type=='Polygon'
                 and allowed_region.equals(allowed_region.envelope))
    for k,layer in enumerate(layers):
        signals={kind:np.zeros(len(layer),dtype=bool) for kind in KINDS}
        # Forecast occupancy intervals are shared by every cell in this layer.
        # Keep original restriction order so explanations/masks remain identical.
        layer_time=raw.nodes[layer[0]]['time'] if layer else None
        if not layer:
            prohibited.append(signals);continue
        cells=[raw.nodes[n]['cell'] for n in layer]
        coordinates=np.array([c.position_bounds for c in cells])
        velocities=np.array([c.velocity_intervals[0] for c in cells])
        for original in restrictions:
            if 'temporal' in original.kind:
                if original.active is None:raise ValueError('Temporal restriction lacks a prohibited time interval')
                if not original.active[0]<=layer_time<original.active[1]:continue
            restriction=restriction_at(original,layer_time);e,f,g,h=restriction.region.bounds
            mask=(coordinates[:,2]>=e)&(coordinates[:,0]<=g)&(coordinates[:,3]>=f)&(coordinates[:,1]<=h)
            if restriction.kind.endswith('speed'):
                if restriction.prohibited_velocity is None:raise ValueError('Speed restriction lacks a prohibited velocity set')
                lo,hi=restriction.prohibited_velocity
                mask &= (velocities[:,1]>lo+1e-9)&(velocities[:,0]<hi)
            if not mask.any():continue
            rectangle=(restriction.region.geom_type=='Polygon' and restriction.region.equals(restriction.region.envelope))
            for index in np.flatnonzero(mask):
                if not rectangle and not cells[index].position.intersects(restriction.region):continue
                signals[restriction.kind][index]=True
                rejected.setdefault(layer[index],[]).append(restriction.source)
        if allowed_region is not None:
            e,f,g,h=allowed_bounds
            inside=(coordinates[:,0]>=e)&(coordinates[:,1]>=f)&(coordinates[:,2]<=g)&(coordinates[:,3]<=h)
            for index in range(len(layer)):
                if not inside[index] or (not rectangular and not allowed_region.covers(cells[index].position)):
                    signals['spatial'][index]=True;rejected.setdefault(layer[index],[]).append('road boundary')
        prohibited.append(signals)
    # Build all sparse transition coordinates in one edge pass. Re-scanning the
    # full graph once per layer dominates large 60-step reachable sets.
    layer_edges=[[] for _ in range(horizon)]
    for u,v in raw.edges:
        k=raw.nodes[u]['layer']
        layer_edges[k].append((indices[k+1][v],indices[k][u]))
    for k,edges in enumerate(layer_edges):
        rows,cols=zip(*edges) if edges else ([],[])
        transitions.append(csr_matrix((np.ones(len(edges),dtype=bool),(rows,cols)),
                                     shape=(len(layers[k+1]),len(layers[k])),dtype=bool))
    forward=[]
    for k,layer in enumerate(layers):
        permitted=~np.logical_or.reduce(list(prohibited[k].values()))
        r=np.array([n==root for n in layer]) if k==0 else np.asarray(transitions[k-1]@forward[k-1],dtype=bool)
        forward.append(r & permitted)
    viable=[v.copy() for v in forward]
    for k in range(horizon-1,-1,-1):
        viable[k] &= np.asarray(transitions[k].T@viable[k+1],dtype=bool)
    keep={node for layer,mask in zip(layers,viable) for node,retained in zip(layer,mask) if retained}
    graph=ordered_induced_copy(raw,keep)
    return Adjustment(graph,layers,prohibited,forward,viable,transitions,rejected,
                      root not in graph or not viable[-1].any())


def assert_terminal_viability(adjustment):
    graph=adjustment.graph;root=graph.graph['root'];horizon=graph.graph['horizon']
    if not graph:return
    if root not in graph:raise AssertionError('Retained graph has no initial state')
    reachable=nx.descendants(graph,root)|{root}
    terminals=[n for n in graph if graph.nodes[n]['layer']==horizon]
    # One reverse traversal from all terminal nodes, rather than repeating a
    # complete ancestor traversal for each terminal cell.
    backward=set(terminals);pending=list(terminals)
    while pending:
        for parent in graph.predecessors(pending.pop()):
            if parent not in backward:backward.add(parent);pending.append(parent)
    if set(graph)!=reachable or set(graph)!=backward:raise AssertionError('Retained dead end or disconnected state')
