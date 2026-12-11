"""Read-only instrumentation of one unchanged native construction trial."""
import argparse,inspect,json,pickle,sys,time,tracemalloc
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns import native
from tools.campaigns.common import save


def rule_record(rule):
    return {'source':rule.source,'kind':rule.kind,'category':rule.category,
            'region_wkt':rule.region.wkt,'prohibited_velocity':rule.prohibited_velocity,
            'active_interval':rule.active,'protected':rule.protected,'motion':rule.motion,
            'reference_time':rule.reference_time,'acceleration':rule.acceleration}


def instrument(folder):
    from kars.research.planner import ResearchPlanner
    from kars.research.knowledge import ResearchKnowledge
    original=ResearchPlanner.plan;query=ResearchKnowledge.restrictions
    baseline=None;last_memory=-1;standstill=False;records=[];last_rules=[]
    tracemalloc.start(10)
    def observed(self,state,knowledge,allowed_region,road_center,length=5.,width=1.8):
        nonlocal baseline,last_memory,standstill,last_rules
        caller=inspect.currentframe().f_back
        start=time.perf_counter();result=original(self,state,knowledge,allowed_region,road_center,length,width)
        if state.time<4-1e-8:return result
        graph=result.adjustment.graph;horizon=self.offline.steps if hasattr(self.offline,'steps') else result.raw.graph['horizon']
        layer_counts=Counter(d['layer'] for _,d in graph.nodes(data=True))
        terminal=[n for n,d in result.raw.nodes(data=True) if d['layer']==horizon]
        rejected=Counter(source for n in terminal for source in result.adjustment.rejected.get(n,[]))
        local=caller.f_locals;con=local.get('con');kg=local.get('kg')
        row={'time':state.time,'state':state.vector().tolist(),'planner_feasible':result.feasible,
             'reason':result.reason,'raw_nodes':len(result.raw),'terminal_viable_node_count':len(graph),
             'final_layer_viable_node_count':layer_counts.get(horizon,0),'viable_nodes_by_layer':dict(layer_counts),
             'adjustment_failure':result.adjustment.failure,'terminal_cells_rejected_by_source':dict(rejected),
             'all_rejected_cells_by_source':dict(Counter(s for reasons in result.adjustment.rejected.values() for s in reasons)),
             'last_viable_cells_removed_by':None if not result.adjustment.failure else 'Requires saved raw graph counterfactual; multiple restrictions may jointly cut paths',
             'restriction_count':len(result.restrictions),'restrictions_in_force':[rule_record(r) for r in result.restrictions],
             'search_chain':result.search.chain if result.search else None,'search_cost':result.search.cost if result.search else None,
             'fallback_expected':not result.feasible,'fallback_speed_if_safe_stop':max(0.,state.vx-abs(self.model.inputs.lower[0])*self.model.dt) if not result.feasible else None,
             'fallback_offset_if_safe_stop':0. if not result.feasible else None,
             'fallback_command_scope':'Actual command is joined from actuation.json/ego.csv after execution; no command altered',
             'planner_elapsed_seconds':time.perf_counter()-start,
             'log_buffers':{name:{'count':len(local[name]),'shallow_bytes':sys.getsizeof(local[name])} for name in ('rows','traffic','plans','actuation','fault_events') if name in local},
             'rdf':{'contexts':len(list(kg.dataset.graphs())),'static_triples':len(kg.static),'current_triples':len(kg.dynamic)} if kg else None}
        if result.feasible:
            row['trajectory']={'states':[[s.time,*s.vector().tolist()] for s in result.trajectory.states],
                               'controls':result.trajectory.controls.tolist(),'objective':result.trajectory.objective,
                               'message':result.trajectory.message}
        if con is not None:
            try:
                row['sumo']={'leader':con.vehicle.getLeader('ego',200.),'speed_mode':con.vehicle.getSpeedMode('ego'),
                             'lane_change_mode':con.vehicle.getLaneChangeMode('ego'),'lateral_speed':con.vehicle.getLateralSpeed('ego'),
                             'lane_id':con.vehicle.getLaneID('ego'),'lane_position':con.vehicle.getLanePosition('ego'),
                             'stop_state':con.vehicle.getStopState('ego'),'min_gap':con.vehicle.getMinGap('ego')}
            except Exception as error:row['sumo_read_error']=str(error)
        first_stop=not standstill and state.vx<.1
        if first_stop:standstill=True
        if baseline is None or state.time-last_memory>=20-1e-8 or first_stop:
            snap=tracemalloc.take_snapshot();current,peak=tracemalloc.get_traced_memory()
            memory={'time':state.time,'python_traced_current_bytes':current,'python_traced_peak_bytes':peak,
                    'positive_allocation_growth_since_first':[],'top_live_allocations':[{'location':str(s.traceback),'bytes':s.size,'count':s.count} for s in snap.statistics('lineno')[:20]]}
            if baseline is not None:memory['positive_allocation_growth_since_first']=[{'location':str(s.traceback),'bytes_delta':s.size_diff,'count_delta':s.count_diff} for s in snap.compare_to(baseline,'lineno') if s.size_diff>0][:25]
            if baseline is None:baseline=snap
            with (folder/'allocation_samples.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(memory)+'\n')
            last_memory=state.time
        if len(records)==0 or first_stop or result.adjustment.failure:
            capture={'time':state.time,'state':state,'raw':result.raw,'restrictions':result.restrictions,
                     'allowed':allowed_region,'center':road_center,'model':self.model,'length':length,'width':width}
            file=folder/('planner_capture_'+str(len(records))+'.pkl');file.write_bytes(pickle.dumps(capture,pickle.HIGHEST_PROTOCOL));row['capture_file']=file.name
        with (folder/'planner_replans.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row,default=str)+'\n')
        records.append({'time':state.time,'feasible':result.feasible,'nodes':len(graph)});last_rules=result.restrictions
        return result
    ResearchPlanner.plan=observed
    return {'planner_plan_observer':True,'tracemalloc_frames':10,'planner_calls_modified':False,'returned_plan_unchanged':True}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--spec',type=Path,required=True);parser.add_argument('--observe',action='store_true');args=parser.parse_args()
    spec=json.loads(args.spec.read_text());folder=native.trial_folder(spec);folder.mkdir(parents=True,exist_ok=True)
    if args.observe:save(folder/'OBSERVATION_SCOPE.json',instrument(folder))
    row=native.execute(spec);print(json.dumps(row,default=str),flush=True)


if __name__=='__main__':main()
