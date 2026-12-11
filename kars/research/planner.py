"""Research pipeline using cached geometry, semantic restrictions and Eq. 26-31."""
from dataclasses import dataclass,replace
import math
import time
from shapely.geometry import box
from .reachability import OfflineReachability
from .adjustment import adjust_reachable_set,assert_terminal_viability,ordered_induced_copy
from .corridors import drivable_areas,ranked_corridors
from .search import dynamic_programming,witness_dynamic_programming,layer_regions,SearchBudgetExceeded
from .costs import merge_subcorridor
from .trajectory import optimize_trajectory
from .viability import refine_continuous_viability,ViabilityBudgetExceeded


def configuration_space(restriction,length,width,margin=0.):
    if not math.isfinite(margin) or margin<0:raise ValueError('Invalid inflation margin')
    if restriction.category not in ('RoadBlock','construction','accident','Vehicle','PassengerVehicle','Pedestrian','LaneMarking','Walkway'):
        return restriction
    # Axis-aligned rectangle Minkowski sum for a front-bumper ego reference.
    # Arbitrary polygon bounding boxes are conservative, not exact Minkowski sums.
    a,b,c,d=restriction.region.bounds
    return replace(restriction,region=box(a-margin,b-width/2-margin,c+length+margin,d+width/2+margin))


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
    viability_diagnostics: dict | None = None
    search_diagnostics: dict | None = None

    @property
    def feasible(self):return self.trajectory is not None and self.trajectory.feasible


class ResearchPlanner:
    def __init__(self,cache,model,steps,grid,cost_weights,trajectory_weights,merge_threshold,emergency_relax_infrastructure=False,
                 corridor_revision=True,continuous_viability=False,trajectory_solver='hybrid',continuous_viability_mode='bounds',
                 inflation_margin=0.,segment_checker='legacy'):
        if not math.isfinite(inflation_margin) or inflation_margin<0:raise ValueError('Inflation margin must be finite and nonnegative')
        self.model=model
        self.offline=OfflineReachability.load(cache,model,steps,grid)
        self.cost_weights=cost_weights;self.trajectory_weights=trajectory_weights
        self.merge_threshold=merge_threshold
        self.emergency_relax_infrastructure=emergency_relax_infrastructure
        self.corridor_revision=corridor_revision
        self.continuous_viability=continuous_viability
        self.trajectory_solver=trajectory_solver
        self.continuous_viability_mode=continuous_viability_mode
        self.inflation_margin=inflation_margin
        self.segment_checker=segment_checker

    def plan(self,state,knowledge,allowed_region,road_center,length=5.,width=1.8):
        timings={}
        def run(name,call):
            t=time.perf_counter()
            try:return call()
            finally:timings[name]=(time.perf_counter()-t)*1000
        restrictions=run('knowledge',lambda:[configuration_space(r,length,width,self.inflation_margin) for r in knowledge.restrictions()])
        raw=run('projection',lambda:self.offline.project(state,self.model.states))
        adjusted=run('adjustment',lambda:adjust_reachable_set(raw,restrictions,allowed_region))
        would_trigger=adjusted.failure
        relaxed=()
        if adjusted.failure and self.emergency_relax_infrastructure:
            relaxed=tuple(r.source for r in restrictions if not r.protected and r.category in ('construction','LaneMarking'))
            restrictions=[r for r in restrictions if r.source not in relaxed]
            adjusted=run('emergency_adjustment',lambda:adjust_reachable_set(raw,restrictions,allowed_region))
        result=ResearchPlan(raw,adjusted,None,None,None,restrictions,timings,'No terminal-viable reachable set',relaxed)
        result.infrastructure_relaxation_would_trigger=would_trigger
        if adjusted.failure:return result
        if self.continuous_viability:
            try:refined=run('continuous_viability',lambda:refine_continuous_viability(adjusted.graph,self.model,mode=self.continuous_viability_mode))
            except ViabilityBudgetExceeded as error:
                result.reason=str(error);result.viability_diagnostics={'certified':False,'budget_exceeded':True};return result
            original_nodes=set(adjusted.graph)
            adjusted.graph=refined.graph
            retained={d['original_node'] for _,d in adjusted.graph.nodes(data=True)}
            for node in original_nodes-retained:adjusted.rejected.setdefault(node,[]).append('no compatible state continuation')
            adjusted.viable=[mask & [n in retained for n in layer] for mask,layer in zip(adjusted.viable,adjusted.layers)]
            adjusted.failure=adjusted.graph.graph['root'] not in adjusted.graph
            result.viability_diagnostics={'certified':True,'removed_cells':refined.removed_cells,
                'tightened_cells':refined.tightened_cells,'result_pieces':refined.pieces,
                'all_states_certified':self.continuous_viability_mode=='exact',
                'scope':refined.scope+'; continuous collision checks remain separate'}
            if adjusted.failure:
                result.reason='No continuous-state compatible terminal continuation';return result
        assert_terminal_viability(adjusted)
        areas=run('areas',lambda:drivable_areas(adjusted.graph))
        candidates=run('corridors',lambda:ranked_corridors(areas))
        references=layer_regions(adjusted.graph)
        for index,corridor in enumerate(candidates):
            suffix='' if index==0 else '_alternative_'+str(index)
            result.corridor=corridor
            graph=ordered_induced_copy(adjusted.graph,corridor.members)
            result.search=run('dp'+suffix,lambda:dynamic_programming(graph,self.cost_weights,road_center,references))
            if not result.search.chain:
                result.reason='Area sequence has no compatible sub-RS chain';continue
            def smooth(stage):
                merged=run(stage+'_merging'+suffix,lambda:merge_subcorridor(graph,result.search.chain,result.search.values,self.merge_threshold))
                return run(stage+suffix,lambda:optimize_trajectory(state,[r['geometry'] for r in merged],self.model,self.trajectory_weights,
                    restrictions,allowed_region,revise=self.corridor_revision,solver=self.trajectory_solver,segment_checker=self.segment_checker))
            # Preserve the public stage names used by experiment instrumentation.
            merged=run('merging'+suffix,lambda:merge_subcorridor(graph,result.search.chain,result.search.values,self.merge_threshold))
            result.trajectory=run('sqp'+suffix,lambda:optimize_trajectory(state,[r['geometry'] for r in merged],self.model,self.trajectory_weights,
                restrictions,allowed_region,revise=self.corridor_revision,solver=self.trajectory_solver,segment_checker=self.segment_checker))
            if not result.trajectory.feasible:
                try:
                    result.search=run('witness_dp'+suffix,lambda:witness_dynamic_programming(graph,self.model,
                        self.cost_weights,road_center,references))
                except SearchBudgetExceeded as error:
                    result.reason=str(error);continue
                if result.search.chain:result.trajectory=smooth('witness_sqp')
            result.reason='validated joint dynamics trajectory' if result.feasible else result.trajectory.message
            if result.feasible:break
        return result
