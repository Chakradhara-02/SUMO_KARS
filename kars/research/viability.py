"""Optional continuous-state suffix refinement of the paper's cell graph.

The paper's Boolean cell abstraction remains available. This reconstruction
keeps unions of Cartesian products of convex (position,velocity) polygons,
instead of convexifying incompatible suffixes into a false certificate.
It certifies Eq. 11 trajectories at planning instants; swept collision checks
remain a separate requirement. Resource exhaustion raises, never certifies a
partially refined graph.
"""
from dataclasses import dataclass
from functools import lru_cache
import time
import networkx as nx
import numpy as np
from shapely.geometry import MultiPoint
from shapely.ops import unary_union
from .reachability import vertices,SubReachableSet,advance_axis


class ViabilityBudgetExceeded(RuntimeError):
    pass


@lru_cache(maxsize=16384)
def predecessor_axis(target,dt,lower,upper):
    v=vertices(target)@np.array([[1,0],[-dt,1]],dtype=float)
    b=np.array([dt*dt/2,-dt])
    return MultiPoint(np.vstack([v+b*lower,v+b*upper])).convex_hull


def convex_intersection(a,b):
    # Both inputs are convex by construction. GEOS may expose dangling
    # zero-area fragments at coincident floating-point edges; normalize their
    # representation without convexifying a genuine union of suffix labels.
    return a.intersection(b).convex_hull


@dataclass
class ViabilityRefinement:
    graph: object
    removed_cells: int
    tightened_cells: int
    pieces: int
    elapsed_ms: float
    scope: str = 'exact suffix subsets at planning instants'


def refine_continuous_viability(graph,model,max_pieces=50000,max_seconds=30.,mode='bounds'):
    if mode=='exact':return _refine_exact(graph,model,max_pieces,max_seconds)
    if mode!='bounds':raise ValueError('Unknown continuous viability mode')
    return _refine_bounds(graph,model)


def _refine_bounds(graph,model):
    """Fast necessary-condition pre-pass using outer axial suffix sets.

    Convex hulls deliberately over-approximate disjoint layer regions. This
    can retain false positives, but cannot remove an exactly feasible state.
    It is not an all-contained-states certificate. Exact union refinement is
    separately selectable and resource bounded.
    """
    started=time.perf_counter();horizon=graph.graph['horizon'];layers=[[] for _ in range(horizon+1)]
    for n,data in graph.nodes(data=True):layers[data['layer']].append(n)
    outer=[]
    for axis in ('longitudinal','lateral'):
        sets=[unary_union([getattr(graph.nodes[n]['cell'],axis) for n in nodes]).convex_hull for nodes in layers]
        for k in range(horizon-1,0,-1):
            i=0 if axis=='longitudinal' else 1
            sets[k]=convex_intersection(sets[k],predecessor_axis(sets[k+1],model.dt,model.inputs.lower[i],model.inputs.upper[i]))
            if sets[k].is_empty:
                empty=graph.subgraph([]).copy()
                return ViabilityRefinement(empty,len(graph),0,0,(time.perf_counter()-started)*1000,'outer necessary-condition pruning')
        outer.append(sets)
    refined=nx.DiGraph();refined.graph.update(graph.graph);tightened=0
    for n,data in graph.nodes(data=True):
        cell=data['cell'];k=data['layer']
        x=convex_intersection(cell.longitudinal,outer[0][k]) if k else cell.longitudinal
        y=convex_intersection(cell.lateral,outer[1][k]) if k else cell.lateral
        if x.is_empty or y.is_empty:continue
        tightened+=not x.equals(cell.longitudinal) or not y.equals(cell.lateral)
        refined.add_node(n,**{**data,'cell':SubReachableSet(cell.step,cell.index,x,y),'original_node':n,
                             'continuation_scope':'necessary outer suffix condition only'})
    futures={n:(advance_axis(d['cell'].longitudinal,model.dt,model.inputs.lower[0],model.inputs.upper[0]),
                advance_axis(d['cell'].lateral,model.dt,model.inputs.lower[1],model.inputs.upper[1]))
             for n,d in refined.nodes(data=True) if d['layer']<horizon}
    for a,b in graph.edges:
        if a not in refined or b not in refined:continue
        cell=refined.nodes[b]['cell']
        if all(image.intersects(target) or image.distance(target)<1e-10 for image,target in
               zip(futures[a],(cell.longitudinal,cell.lateral))):refined.add_edge(a,b)
    root=graph.graph['root']
    forward=nx.descendants(refined,root)|{root} if root in refined else set()
    backward={n for n,d in refined.nodes(data=True) if d['layer']==horizon};pending=list(backward)
    while pending:
        for p in refined.predecessors(pending.pop()):
            if p not in backward:backward.add(p);pending.append(p)
    refined=refined.subgraph(forward & backward).copy()
    refined.graph['continuous_viability_refined']='outer bounds'
    return ViabilityRefinement(refined,len(graph)-len(refined),tightened,len(refined),
                               (time.perf_counter()-started)*1000,'outer necessary-condition pruning')


def _refine_exact(graph,model,max_pieces,max_seconds):
    started=time.perf_counter();suffix={};total=0;tightened=0
    order=list(nx.topological_sort(graph));horizon=graph.graph['horizon']
    for n in reversed(order):
        if time.perf_counter()-started>max_seconds:raise ViabilityBudgetExceeded('Continuous viability time budget exceeded')
        cell=graph.nodes[n]['cell'];pieces=[]
        if cell.step==horizon:pieces=[(cell.longitudinal,cell.lateral)]
        else:
            for child in graph.successors(n):
                for tx,ty in suffix.get(child,()):
                    x=convex_intersection(cell.longitudinal,predecessor_axis(tx,model.dt,model.inputs.lower[0],model.inputs.upper[0]))
                    if x.is_empty:continue
                    y=convex_intersection(cell.lateral,predecessor_axis(ty,model.dt,model.inputs.lower[1],model.inputs.upper[1]))
                    if y.is_empty:continue
                    if any(px.covers(x) and py.covers(y) for px,py in pieces):continue
                    pieces=[(px,py) for px,py in pieces if not (x.covers(px) and y.covers(py))]
                    # Coalesce only exact Cartesian unions. Convexifying a
                    # disconnected union or mixing two different x/y suffixes
                    # would reintroduce the incompatible-history defect.
                    changed=True
                    while changed:
                        changed=False
                        for i,(px,py) in enumerate(pieces):
                            if py.equals(y):
                                union=px.union(x);hull=union.convex_hull
                                if hull.equals(union):x=hull;pieces.pop(i);changed=True;break
                            if px.equals(x):
                                union=py.union(y);hull=union.convex_hull
                                if hull.equals(union):y=hull;pieces.pop(i);changed=True;break
                    pieces.append((x,y))
                    if total+len(pieces)>max_pieces:raise ViabilityBudgetExceeded('Continuous viability piece budget exceeded')
        if pieces:
            suffix[n]=pieces;total+=len(pieces)
            if len(pieces)!=1 or not pieces[0][0].equals(cell.longitudinal) or not pieces[0][1].equals(cell.lateral):tightened+=1
    refined=nx.DiGraph();refined.graph.update(graph.graph);identifiers={}
    for n in order:
        cell=graph.nodes[n]['cell'];ids=[]
        for i,(x,y) in enumerate(suffix.get(n,())):
            identifier=n if i==0 else ('viable_piece',n,i)
            data=dict(graph.nodes[n]);data.update(cell=SubReachableSet(cell.step,cell.index,x,y),original_node=n,
                                                   continuation_scope='Eq.11 planning instants')
            refined.add_node(identifier,**data);ids.append(identifier)
        identifiers[n]=ids
    for n in order:
        for source in identifiers[n]:
            cell=refined.nodes[source]['cell']
            future=[advance_axis(p,model.dt,lo,hi) for p,lo,hi in zip(
                [cell.longitudinal,cell.lateral],model.inputs.lower,model.inputs.upper)]
            for child in graph.successors(n):
                for target in identifiers[child]:
                    c=refined.nodes[target]['cell']
                    if all(image.intersects(target) or image.distance(target)<1e-10 for image,target in
                           zip(future,(c.longitudinal,c.lateral))):refined.add_edge(source,target)
    # Backward refinement can leave suffixes not reachable from the observed
    # singleton. Remove those disconnected pieces without filling any gaps.
    root=graph.graph['root']
    if root in refined:
        refined=refined.subgraph(nx.descendants(refined,root)|{root}).copy()
    else:refined=refined.subgraph([]).copy()
    originals={d['original_node'] for _,d in refined.nodes(data=True)}
    refined.graph['continuous_viability_refined']=True
    return ViabilityRefinement(refined,len(graph)-len(originals),tightened,len(refined),
                               (time.perf_counter()-started)*1000)
