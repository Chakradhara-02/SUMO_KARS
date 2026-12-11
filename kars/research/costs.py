"""Eq. 27 terms and Section IV-B rectangular sub-corridor merging.

The article does not disclose alpha values, merge threshold, or the norm for
its 'velocity difference'. Callers must provide weights/threshold explicitly.
We declare Euclidean absolute differences, positive extent ratio, SI metres
and m/s; these are auditable interpretations, not recovered author settings.
"""
from dataclasses import dataclass
import math
import numpy as np
from shapely.ops import unary_union


@dataclass(frozen=True)
class CostWeights:
    center: float
    extent: float
    velocity: float

    def __post_init__(self):
        if not all(math.isfinite(v) and v>=0 for v in (self.center,self.extent,self.velocity)):
            raise ValueError('Cost weights must be finite and nonnegative')


def center_velocity(cell):
    return np.array([cell.longitudinal.centroid.y,cell.lateral.centroid.y])


def cost_terms(previous,current,layer_region,road_center):
    region=current.position
    f1=region.centroid.distance(road_center)
    full=layer_region.bounds[2]-layer_region.bounds[0]
    extent=region.bounds[2]-region.bounds[0]
    f2=extent/full if full>1e-12 else 0.
    f3=float(np.linalg.norm(center_velocity(current)-center_velocity(previous)))
    return float(f1),float(f2),f3


def subcorridor_cost(previous,current,layer_region,road_center,weights):
    f1,f2,f3=cost_terms(previous,current,layer_region,road_center)
    return weights.center*f1+weights.extent*f2+weights.velocity*f3


def merge_subcorridor(graph,chain,dp_costs,threshold):
    if not math.isfinite(threshold) or threshold<0:raise ValueError('Explicit nonnegative merge threshold required')
    merged=[];by_layer={}
    for node,data in graph.nodes(data=True):
        if node in dp_costs:by_layer.setdefault(data['layer'],[]).append(node)
    for selected in chain:
        layer=graph.nodes[selected]['layer'];region=graph.nodes[selected]['cell'].position
        members={selected}
        candidates=[n for n in by_layer.get(layer,[]) if n!=selected
                    and abs(dp_costs[n]-dp_costs[selected])<threshold]
        changed=True
        while changed:
            changed=False
            for node in list(candidates):
                cell=graph.nodes[node]['cell'].position
                if not region.intersects(cell):continue
                combined=unary_union([region,cell]);rectangle=combined.envelope
                if combined.area>1e-12 and abs(rectangle.area-combined.area)<=1e-9 and rectangle.covers(combined):
                    region=combined;members.add(node);candidates.remove(node);changed=True
        merged.append({'step':layer,'geometry':region,'members':frozenset(members)})
    return merged
