"""Eq. 28 minimum-cost chain on a viable geometric sub-RS temporal DAG."""
from dataclasses import dataclass
import math
import heapq
import time
import networkx as nx
from shapely.ops import unary_union
from .costs import center_velocity
from .reachability import advance_axis,axial_parts


@dataclass
class SearchResult:
    chain: list
    cost: float
    values: dict


class SearchBudgetExceeded(RuntimeError):
    pass


def witness_dynamic_programming(graph,model,weights,road_center,reference_regions=None,max_labels=50000):
    """Refine Eq. 28 into a multitree with compatible continuous prefix sets.

    Pairwise existential T links are not transitive witnesses. Each label keeps
    the exact independent axial polygon reachable along its entire prefix.
    Only lower-cost labels whose sets cover another label can dominate it.
    Resource exhaustion raises explicitly, never returns an uncertified chain.
    """
    root=graph.graph['root'];horizon=graph.graph['horizon']
    if root not in graph:return SearchResult([],math.inf,{})
    regions=reference_regions if reference_regions is not None else layer_regions(graph)
    base={};velocity={}
    for node in graph:
        cell=graph.nodes[node]['cell'];p=cell.position;full=regions[cell.step].bounds[2]-regions[cell.step].bounds[0]
        base[node]=weights.center*p.centroid.distance(road_center)+weights.extent*((p.bounds[2]-p.bounds[0])/full if full>1e-12 else 0)
        velocity[node]=center_velocity(cell)
    # Reverse Bellman lower bounds ignore prefix-set compatibility. They are
    # admissible for label-setting search and avoid expanding every history.
    suffix={}
    for node in reversed(list(nx.topological_sort(graph))):
        if graph.nodes[node]['layer']==horizon:suffix[node]=0.
        else:
            choices=[]
            for child in graph.successors(node):
                if child in suffix:
                    dv=velocity[child]-velocity[node]
                    choices.append(base[child]+weights.velocity*math.hypot(*dv)+suffix[child])
            if choices:suffix[node]=min(choices)
    if root not in suffix:return SearchResult([],math.inf,{})
    cell=graph.nodes[root]['cell']
    first={'node':root,'cost':0.,'x':cell.longitudinal,'y':cell.lateral,'parent':None,'active':True}
    labels={root:[first]};queue=[(suffix[root],0,first)];created=1;started=time.perf_counter()
    while queue:
        if time.perf_counter()-started>20:raise SearchBudgetExceeded('Continuous-witness search exceeded the declared 20-second budget')
        _,_,label=heapq.heappop(queue)
        if not label['active']:continue
        node=label['node']
        if graph.nodes[node]['layer']==horizon:
            chain=[];item=label
            while item is not None:chain.append(item['node']);item=item['parent']
            return SearchResult(list(reversed(chain)),label['cost'],
                {n:min(a['cost'] for a in items) for n,items in labels.items()})
        future=[advance_axis(label[axis],model.dt,model.inputs.lower[i],model.inputs.upper[i]) for i,axis in enumerate(['x','y'])]
        for child in graph.successors(node):
            if child not in suffix:continue
            cell=graph.nodes[child]['cell']
            x=future[0].intersection(cell.longitudinal);y=future[1].intersection(cell.lateral)
            if x.is_empty or y.is_empty:continue
            dv=velocity[child]-velocity[node];cost=label['cost']+base[child]+weights.velocity*math.hypot(*dv)
            current=labels.setdefault(child,[])
            for x_part in axial_parts(x):
                for y_part in axial_parts(y):
                    if any(a['cost']<=cost and a['x'].covers(x_part) and a['y'].covers(y_part) for a in current):continue
                    dominated=[a for a in current if cost<=a['cost'] and x_part.covers(a['x']) and y_part.covers(a['y'])]
                    for a in dominated:a['active']=False;current.remove(a)
                    following={'node':child,'cost':cost,'x':x_part,'y':y_part,'parent':label,'active':True}
                    current.append(following);created+=1;heapq.heappush(queue,(cost+suffix[child],created,following))
                    if max_labels is not None and created>max_labels:raise SearchBudgetExceeded('Continuous-witness multitree label budget exhausted')
    return SearchResult([],math.inf,{n:min(a['cost'] for a in items) for n,items in labels.items()})


def layer_regions(graph):
    layers=[[] for _ in range(graph.graph['horizon']+1)]
    for _,data in graph.nodes(data=True):layers[data['layer']].append(data['cell'].position)
    # Preserve each union's original geometry order, including empty layers.
    return {k:unary_union(geometries) for k,geometries in enumerate(layers)}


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
