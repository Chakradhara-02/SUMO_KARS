"""Eq. 20-25 with Boolean-semiring propagation and terminal viability."""
from dataclasses import dataclass
import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix

from .restrictions import KINDS, forbidden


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


def adjust_reachable_set(raw,restrictions,allowed_region=None):
    horizon=raw.graph['horizon'];root=raw.graph['root']
    layers=[[] for _ in range(horizon+1)]
    for node,data in raw.nodes(data=True):layers[data['layer']].append(node)
    layers=[sorted(layer) for layer in layers]
    indices=[{n:i for i,n in enumerate(layer)} for layer in layers]
    prohibited=[];rejected={};transitions=[]
    bounded=[(r,r.region.bounds) for r in restrictions]
    allowed_bounds=allowed_region.bounds if allowed_region is not None else None
    rectangular=(allowed_region is not None and allowed_region.geom_type=='Polygon'
                 and allowed_region.equals(allowed_region.envelope))
    for k,layer in enumerate(layers):
        signals={kind:np.zeros(len(layer),dtype=bool) for kind in KINDS}
        # Forecast occupancy intervals are shared by every cell in this layer.
        # Keep original restriction order so explanations/masks remain identical.
        layer_time=raw.nodes[layer[0]]['time'] if layer else None
        candidates=[(r,b) for r,b in bounded if r.kind not in KINDS or 'temporal' not in r.kind
                    or r.active is None or layer_time is None or r.active[0]<=layer_time<r.active[1]]
        for index,node in enumerate(layer):
            cell=raw.nodes[node]['cell'];time=raw.nodes[node]['time'];reasons=[]
            for restriction,bounds in candidates:
                if forbidden(cell,time,restriction,bounds):
                    signals[restriction.kind][index]=True;reasons.append(restriction.source)
            if allowed_region is not None:
                a,b,c,d=cell.position_bounds;e,f,g,h=allowed_bounds
                inside=e<=a and f<=b and c<=g and d<=h
                # An axis-aligned rectangle is covered by an axis-aligned
                # rectangular allowed region iff its bounding box is covered.
                outside=not inside or (not rectangular and not allowed_region.covers(cell.position))
            else:outside=False
            if outside:
                signals['spatial'][index]=True;reasons.append('road boundary')
            if reasons:rejected[node]=reasons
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
    graph=raw.subgraph(keep).copy()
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
