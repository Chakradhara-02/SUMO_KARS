"""Research pipeline using cached geometry, semantic restrictions and Eq. 26-31."""
from dataclasses import dataclass,replace
import time
from shapely.geometry import box
from .reachability import OfflineReachability
from .adjustment import adjust_reachable_set,assert_terminal_viability
from .corridors import drivable_areas,select_corridor
from .search import dynamic_programming,witness_dynamic_programming,layer_regions,SearchBudgetExceeded
from .costs import merge_subcorridor
from .trajectory import optimize_trajectory


def configuration_space(restriction,length,width):
    if restriction.category not in ('RoadBlock','construction','accident','Vehicle','PassengerVehicle','Pedestrian','LaneMarking','Walkway'):
        return restriction
    # Axis-aligned rectangle Minkowski sum for a front-bumper ego reference.
    # Arbitrary polygon bounding boxes are conservative, not exact Minkowski sums.
    a,b,c,d=restriction.region.bounds
    return replace(restriction,region=box(a,b-width/2,c+length,d+width/2))


@dataclass
class ResearchPlan:
    raw: object
    adjustment: object
    corridor: object
    search: object
    trajectory: object
    restrictions: list
    timings_ms: dict
    reason: str
    relaxed_sources: tuple = ()
    infrastructure_relaxation_would_trigger: bool = False

    @property
    def feasible(self):return self.trajectory is not None and self.trajectory.feasible


class ResearchPlanner:
    def __init__(self,cache,model,steps,grid,cost_weights,trajectory_weights,merge_threshold,emergency_relax_infrastructure=False):
        self.model=model
        self.offline=OfflineReachability.load(cache,model,steps,grid)
        self.cost_weights=cost_weights;self.trajectory_weights=trajectory_weights
        self.merge_threshold=merge_threshold
        self.emergency_relax_infrastructure=emergency_relax_infrastructure

    def plan(self,state,knowledge,allowed_region,road_center,length=5.,width=1.8):
        timings={}
        def run(name,call):
            t=time.perf_counter();value=call();timings[name]=(time.perf_counter()-t)*1000;return value
        restrictions=run('knowledge',lambda:[configuration_space(r,length,width) for r in knowledge.restrictions()])
        raw=run('projection',lambda:self.offline.project(state,self.model.states))
        adjusted=run('adjustment',lambda:adjust_reachable_set(raw,restrictions,allowed_region))
        would_trigger=adjusted.failure
        relaxed=()
        if adjusted.failure and self.emergency_relax_infrastructure:
            relaxed=tuple(r.source for r in restrictions if not r.protected and r.category in ('construction','LaneMarking'))
            restrictions=[r for r in restrictions if r.source not in relaxed]
            adjusted=run('emergency_adjustment',lambda:adjust_reachable_set(raw,restrictions,allowed_region))
        assert_terminal_viability(adjusted)
        result=ResearchPlan(raw,adjusted,None,None,None,restrictions,timings,'No terminal-viable reachable set',relaxed)
        result.infrastructure_relaxation_would_trigger=would_trigger
        if adjusted.failure:return result
        areas=run('areas',lambda:drivable_areas(adjusted.graph))
        result.corridor=run('corridors',lambda:select_corridor(areas))
        if result.corridor is None:return result
        graph=adjusted.graph.subgraph(result.corridor.members).copy()
        result.search=run('dp',lambda:dynamic_programming(graph,self.cost_weights,road_center,layer_regions(adjusted.graph)))
        if not result.search.chain:
            result.reason='Area sequence has no compatible sub-RS chain';return result
        merged=run('merging',lambda:merge_subcorridor(graph,result.search.chain,result.search.values,self.merge_threshold))
        result.trajectory=run('sqp',lambda:optimize_trajectory(state,[r['geometry'] for r in merged],
            self.model,self.trajectory_weights,restrictions,allowed_region))
        if not result.trajectory.feasible:
            try:
                result.search=run('witness_dp',lambda:witness_dynamic_programming(graph,self.model,
                    self.cost_weights,road_center,layer_regions(adjusted.graph)))
            except SearchBudgetExceeded as error:
                result.reason=str(error);return result
            if result.search.chain:
                merged=run('witness_merging',lambda:merge_subcorridor(graph,result.search.chain,result.search.values,self.merge_threshold))
                result.trajectory=run('witness_sqp',lambda:optimize_trajectory(state,[r['geometry'] for r in merged],
                    self.model,self.trajectory_weights,restrictions,allowed_region))
        result.reason='validated joint dynamics trajectory' if result.feasible else result.trajectory.message
        return result
