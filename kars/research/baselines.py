"""Matched RS, A* and Frenet sampling; not author-version baseline implementations."""
from dataclasses import replace
from types import SimpleNamespace
import math,time,heapq
import numpy as np
import networkx as nx
from scipy.optimize import linprog
from shapely.geometry import Point
from kars.research.planner import ResearchPlan,configuration_space
from kars.research.search import SearchResult
from kars.research.adjustment import adjust_reachable_set
from kars.research.restrictions import restriction_at
from kars.research.trajectory import TrajectoryResult,segment_valid,_state_effects
from kars.research.dynamics import PointState
from kars.research.reachability import SubReachableSet,advance_axis


def current_frame(restrictions,now):
    """Hold current rules/signals, extrapolate current vehicle velocity only."""
    result=[];seen=set()
    for original in restrictions:
        if original.active and not original.active[0]<=now<original.active[1]:continue
        r=restriction_at(original,now)
        if r.category in ('Vehicle','PassengerVehicle'):
            # One currently active occupancy per actor, not every future slice.
            key=r.source.split('_occupancy_')[0]
            if key in seen:continue
            seen.add(key)
        kind='spatial_speed' if r.prohibited_velocity else 'spatial'
        result.append(replace(r,kind=kind,active=None,reference_time=now,acceleration=None))
    return result


def valid_controls(state,controls,model,restrictions,allowed,segment_checker='legacy'):
    from .safety import checker_for
    check_segment=checker_for(segment_checker)
    states=[state]
    for control in controls:
        if not model.inputs.contains(control) or not check_segment(state,control,model.dt,restrictions,allowed):return None
        try:state=model.step(state,control)
        except ValueError:return None
        if not model.states.contains(state):return None
        states.append(state)
    return states


def _axial_parts(geometry):
    """Keep multipart intersections as separate prefix alternatives.

    Convexifying the union could connect states absent from the intersection.
    GEOS may return points or dangling lines at nearly coincident boundaries.
    """
    if geometry.is_empty:
        return []
    if geometry.geom_type in ('Polygon', 'LineString', 'Point'):
        return [geometry]
    return [part for component in geometry.geoms for part in _axial_parts(component)]


def geometric_astar(graph,target,model,diagnostics=None,*,max_seconds=20.,max_labels=50000):
    """A* axial-prefix labels prevent pairwise lattice links inventing history."""
    began=time.perf_counter()
    details=diagnostics if diagnostics is not None else {}
    def finish(termination,chain=(),labels_generated=0):
        details.update(termination=termination,elapsed_seconds=time.perf_counter()-began,
                       labels_generated=labels_generated,max_seconds=max_seconds,max_labels=max_labels)
        return list(chain)
    root=graph.graph['root'];suffix={target:0.}
    for n in reversed(list(nx.topological_sort(graph))):
        choices=[graph.edges[n,c]['weight']+suffix[c] for c in graph.successors(n) if c in suffix]
        if choices:suffix[n]=min(choices)
    if root not in suffix:return finish('unreachable_target')
    cell=graph.nodes[root]['cell'];first=(root,cell.longitudinal,cell.lateral,None,0.)
    queue=[(suffix[root],0.,0,first)];serial=0;labels={};start=time.perf_counter()
    while queue:
        if serial>max_labels:return finish('label_budget_exhausted',labels_generated=serial)
        if time.perf_counter()-start>max_seconds:return finish('time_budget_exhausted',labels_generated=serial)
        _,_,_,label=heapq.heappop(queue);node,x,y,parent,cost=label
        if node==target:
            chain=[]
            while label is not None:chain.append(label[0]);label=label[3]
            return finish('found',reversed(chain),serial)
        xx=advance_axis(x,model.dt,model.inputs.lower[0],model.inputs.upper[0]);yy=advance_axis(y,model.dt,model.inputs.lower[1],model.inputs.upper[1])
        for child in graph.successors(node):
            if child not in suffix:continue
            cell=graph.nodes[child]['cell'];a=xx.intersection(cell.longitudinal);b=yy.intersection(cell.lateral)
            g=cost+graph.edges[node,child]['weight'];previous=labels.setdefault(child,[])
            for x_part in _axial_parts(a):
                for y_part in _axial_parts(b):
                    if any(c<=g and u.covers(x_part) and v.covers(y_part) for c,u,v in previous):
                        continue
                    previous.append((g,x_part,y_part));serial+=1
                    following=(child,x_part,y_part,label,g)
                    heapq.heappush(queue,(g+suffix[child],-g,serial,following))
    return finish('exhausted',labels_generated=serial)


def cell_inequalities(cell):
    rows=[];rhs=[]
    for geometry,indices in ((cell.longitudinal,(0,1)),(cell.lateral,(2,3))):
        a,b,c,d=geometry.bounds
        for axis,lo,hi in zip(indices,(a,b),(c,d)):
            row=np.zeros(4);row[axis]=1;rows.extend([row,-row]);rhs.extend([hi,-lo])
        if geometry.geom_type=='Polygon':
            points=np.array(geometry.exterior.coords);sign=1 if geometry.exterior.is_ccw else -1
            for p,q in zip(points,points[1:]):
                v=q-p;normal=sign*np.array([v[1],-v[0]]);row=np.zeros(4);row[list(indices)]=normal
                rows.append(row);rhs.append(normal@p)
        elif geometry.geom_type=='LineString':
            p,q=np.array(geometry.coords)[[0,-1]];v=q-p;normal=np.array([v[1],-v[0]])
            row=np.zeros(4);row[list(indices)]=normal;rows.extend([row,-row]);rhs.extend([normal@p,-normal@p])
    return np.array(rows),np.array(rhs)


def unsmoothed_chain(state,chain,graph,model,restrictions,allowed,segment_checker='legacy'):
    effect,free_matrix=_state_effects(len(chain),model.dt);free=free_matrix@state.vector();A=[];b=[]
    for k,node in enumerate(chain[1:],1):
        M,h=cell_inequalities(graph.nodes[node]['cell']);A.append(M@effect[4*k:4*k+4]);b.append(h-M@free[4*k:4*k+4])
    result=linprog(np.zeros(effect.shape[1]),A_ub=np.vstack(A),b_ub=np.concatenate(b),
        bounds=list(zip(model.inputs.lower,model.inputs.upper))*(len(chain)-1),method='highs',
        options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    if not result.success:return None
    controls=result.x.reshape(-1,2);states=valid_controls(state,controls,model,restrictions,allowed,segment_checker)
    return TrajectoryResult(True,states,controls,None,0.,'A* chain LP witness; no smoothing',{'solver':'linear feasibility only'}) if states else None


class MatchedPlanner:
    def __init__(self,planner,method):self.base=planner;self.method=method

    def plan(self,state,knowledge,allowed,center,length=5.,width=1.8):
        start=time.perf_counter();restrictions=knowledge.restrictions()
        if self.method=='RS':
            view=SimpleNamespace(restrictions=lambda:current_frame(restrictions,state.time))
            result=self.base.plan(state,view,allowed,center,length,width);result.method='RS';return result
        if self.method=='ASTAR':
            geometric=[r for r in restrictions if not r.prohibited_velocity and r.category!='TrafficLightStopArea']
            rules=[configuration_space(r,length,width,self.base.inflation_margin) for r in geometric]
            t=time.perf_counter();raw=self.base.offline.project(state,self.base.model.states);projection=(time.perf_counter()-t)*1000
            t=time.perf_counter();adjusted=adjust_reachable_set(raw,rules,allowed);adjustment=(time.perf_counter()-t)*1000
            result=ResearchPlan(raw,adjusted,None,None,None,rules,{'projection':projection,'adjustment':adjustment},'No A* path')
            result.method='ASTAR'
            result.search_diagnostics={'termination':'no_terminal_viable_graph'}
            if adjusted.failure:return result
            search_started=time.perf_counter()
            try:
                return self._astar_trajectory(result,state,allowed,center,rules)
            finally:
                result.timings_ms['search_and_lp']=(time.perf_counter()-search_started)*1000
        if self.method!='FRENET':raise ValueError('Unknown matched baseline')
        return self._frenet(state,restrictions,allowed,start,length,width)

    def _astar_trajectory(self,result,state,allowed,center,rules):
        adjusted=result.adjustment
        graph=adjusted.graph;last=max(d['layer'] for _,d in graph.nodes(data=True));terminals=[n for n,d in graph.nodes(data=True) if d['layer']==last]
        maximum=max(graph.nodes[n]['cell'].position.centroid.x for n in terminals)
        target=min((n for n in terminals if graph.nodes[n]['cell'].position.centroid.x>=maximum-1e-8),key=lambda n:graph.nodes[n]['cell'].position.centroid.distance(center))
        for a,b in graph.edges:graph.edges[a,b]['weight']=graph.nodes[a]['cell'].position.centroid.distance(graph.nodes[b]['cell'].position.centroid)
        result.search_diagnostics={}
        chain=geometric_astar(graph,target,self.base.model,result.search_diagnostics)
        if not chain:
            result.reason='A* '+result.search_diagnostics['termination']
            return result
        result.search=SearchResult(chain,0.,{});result.trajectory=unsmoothed_chain(state,chain,graph,self.base.model,rules,allowed,self.base.segment_checker)
        result.reason='validated unsmoothed A* LP witness' if result.feasible else 'A* selected chain has no continuous safe witness'
        return result

    def _frenet(self,state,restrictions,allowed,start,length,width):
        rules=[configuration_space(r,length,width,self.base.inflation_margin) for r in current_frame(restrictions,state.time)]
        model=self.base.model;n=self.base.offline.steps;T=n*model.dt;candidates=[]
        for ax in (-2.,0.,1.):
            for dy in (-3.,0.,3.):
                # Quintic lateral boundary interpolation; model integration and
                # analytic segment validation remain authoritative, not samples.
                M=np.array([[T**3,T**4,T**5],[3*T**2,4*T**3,5*T**4],[6*T,12*T**2,20*T**3]])
                c3,c4,c5=np.linalg.solve(M,[dy-state.vy*T,-state.vy,0.])
                t=(np.arange(n)+.5)*model.dt;ay=6*c3*t+12*c4*t*t+20*c5*t**3
                controls=np.column_stack([np.full(n,ax),ay]);states=valid_controls(state,controls,model,rules,allowed,self.base.segment_checker)
                if states:
                    score=-(states[-1].x-state.x)+states[-1].y**2*.001+float(np.mean(controls**2))*.1
                    candidates.append((score,states,controls))
        graph=nx.DiGraph();graph.graph.update(root=0,horizon=0)
        graph.add_node(0,layer=0,time=state.time,cell=SubReachableSet(0,(0,0),Point(state.x,state.vx),Point(state.y,state.vy)))
        adjusted=SimpleNamespace(graph=graph,rejected={});result=ResearchPlan(graph,adjusted,None,None,None,rules,{},'No valid Frenet sample')
        result.method='FRENET'
        if candidates:
            score,states,controls=min(candidates,key=lambda row:row[0]);result.trajectory=TrajectoryResult(True,states,controls,score,0.,'validated polynomial-sampling controls',{'solver':'nine fixed samples; not Frenetix'});result.reason='validated Frenet-sampling baseline'
        result.timings_ms['sampling']=(time.perf_counter()-start)*1000
        return result
