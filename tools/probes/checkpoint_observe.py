"""Read-only observers; planner arguments, results and commands are unchanged."""
from collections import Counter
import gc,inspect,json,pickle,sys
from pathlib import Path


def append(file,value):
    with Path(file).open('a',encoding='utf-8') as stream:stream.write(json.dumps(value,default=str)+'\n')


def container_size(value):
    """Reachable Python container bytes; excludes external/native allocations."""
    seen=set()
    def size(obj):
        if id(obj) in seen:return 0
        seen.add(id(obj));total=sys.getsizeof(obj)
        if isinstance(obj,dict):total+=sum(size(k)+size(v) for k,v in obj.items())
        elif isinstance(obj,(list,tuple,set,frozenset)):total+=sum(map(size,obj))
        return total
    return size(value)


def rule_record(rule,time):
    return {'source':rule.source,'kind':rule.kind,'category':rule.category,'bounds':rule.region.bounds,
            'wkb':rule.region.wkb_hex,'prohibited_velocity':rule.prohibited_velocity,'active':rule.active,
            'active_now':rule.active is None or rule.active[0]<=time<rule.active[1],
            'motion':rule.motion,'reference_time':rule.reference_time,'acceleration':rule.acceleration,'protected':rule.protected}


def install(folder):
    from kars.research import sumo,reachability,trajectory,viability
    from traci._vehicle import VehicleDomain
    folder=Path(folder);milestones=set();last_replan={};captured_failure=False;errors=[]
    def error(stage,exc):
        row={'stage':stage,'error':type(exc).__name__+': '+str(exc)};errors.append(row)
        try:append(folder/'observer_errors.jsonl',row)
        except OSError:pass
    original_snapshot=sumo._snapshot
    def snapshot(plan,state,ego,kg,*args,**kwargs):
        nonlocal last_replan,captured_failure
        answer=original_snapshot(plan,state,ego,kg,*args,**kwargs)
        frame=inspect.currentframe().f_back;local=frame.f_locals
        try:
            if state.time<4:return answer
            adj=plan.adjustment;horizon=plan.raw.graph['horizon']
            counts=[int(mask.sum()) for mask in adj.viable]
            terminal_nodes=sum(d['layer']==horizon for _,d in adj.graph.nodes(data=True))
            rules=[rule_record(r,state.time) for r in plan.restrictions]
            record={'time':state.time,'state':state.vector().tolist(),'feasible':plan.feasible,'reason':plan.reason,
                    'raw_nodes':len(plan.raw),'terminal_viable_nodes_total':len(adj.graph),'terminal_layer_nodes':terminal_nodes,
                    'viable_counts_by_layer':counts,'adjustment_failed':adj.failure,
                    'rejected_by_source':dict(Counter(reason for reasons in adj.rejected.values() for reason in reasons)),
                    'restrictions_in_force_now':[r for r in rules if r['active_now']],
                    'restrictions_for_horizon':rules,'last_viable_cells_removed_by':None if not adj.failure else 'posthoc prefix attribution required',
                    'last_viability_loss_note':'No last-cell removal: terminal-viable cells remain' if not adj.failure else 'Original graph and restrictions saved for exact diagnostic attribution',
                    'fallback_required':not plan.feasible,'dp_cost':plan.search.cost if plan.search else None,
                    'selected_chain':plan.search.chain if plan.search else None,
                    'objective':plan.trajectory.objective if plan.trajectory else None,
                    'planned_states':[s.vector().tolist() for s in plan.trajectory.states] if plan.feasible else [],
                    'controls':plan.trajectory.controls.tolist() if plan.feasible else []}
            append(folder/'replan_observations.jsonl',record)
            last_replan={k:record[k] for k in ('time','feasible','terminal_viable_nodes_total','terminal_layer_nodes','reason')}
            counters={'time':state.time,'python_allocated_blocks':sys.getallocatedblocks(),
                      'gc_counts':gc.get_count(),'rdf_contexts':len(list(kg.dataset.graphs())),
                      'current_triples':len(kg.dynamic),'static_triples':len(kg.static),
                      'buffers':{k:len(local[k]) for k in ('rows','traffic','plans','actuation','fault_events') if k in local},
                      'queries':len(kg.queries),'geometry_bounds_cache':reachability.geometry_bounds.cache_info()._asdict(),
                      'translated_cell_cache':reachability._translated_cell.cache_info()._asdict(),
                      'boundary_cache':trajectory._boundary_segments.cache_info()._asdict(),
                      'state_effects_cache':trajectory._state_effects.cache_info()._asdict(),
                      'predecessor_cache':viability.predecessor_axis.cache_info()._asdict()}
            append(folder/'memory_counters.jsonl',counters)
            milestone='first_4s' if 'first_4s' not in milestones else 'first_standstill' if state.vx<.05 and 'first_standstill' not in milestones else 'end_85s' if state.time>=85 and 'end_85s' not in milestones else None
            if milestone:
                milestones.add(milestone)
                buffers={k:local[k] for k in ('rows','traffic','plans','actuation','fault_events') if k in local}
                objects=gc.get_objects();types=Counter(str(type(obj).__module__)+'.'+str(type(obj).__qualname__) for obj in objects);del objects
                append(folder/'memory_census.jsonl',{'milestone':milestone,**counters,
                       'combined_container_bytes_lower_bound':container_size(buffers),
                       'buffer_container_bytes_lower_bounds':{k:container_size(v) for k,v in buffers.items()},
                       'gc_tracked_types':dict(types),'scope':'Python reachable container sizes omit native/GEOS allocations; GC counts omit untracked objects'})
            if adj.failure and not captured_failure:
                captured_failure=True
                from shapely.geometry import box
                allowed=box(ego.length,local['road_low']+ego.width/2,1000,local['road_high']-ego.width/2)
                (folder/'failed_adjustment.pkl').write_bytes(pickle.dumps({'raw':plan.raw,'restrictions':plan.restrictions,'allowed':allowed,'time':state.time},pickle.HIGHEST_PROTOCOL))
            return answer
        except Exception as exc:
            error('snapshot',exc);return answer
        finally:del frame,local
    sumo._snapshot=snapshot
    originals={name:getattr(VehicleDomain,name) for name in ('setSpeed','changeSublane')}
    standstill_seen=False
    def observed(name):
        original=originals[name]
        def command(self,*args,**kwargs):
            nonlocal standstill_seen
            result=original(self,*args,**kwargs)
            vehicle=args[0] if args else kwargs.get('vehID')
            value=args[1] if len(args)>1 else kwargs.get('speed' if name=='setSpeed' else 'latDist')
            if vehicle!='ego':return result
            frame=inspect.currentframe().f_back;local=frame.f_locals
            try:
                if frame.f_code.co_name!='run_research' or 'state' not in local or local['now']<4:return result
                ego=local['ego'];entry=local.get('entry') or {}
                row={'time':local['now'],'command':name,'value':float(value),'ego':ego.record(),
                     'fallback':local['fallback'],'fallback_response':local['fallback_source'] if local['fallback'] else None,
                     'entry':entry,'last_replan':last_replan}
                if name=='setSpeed' and ego.speed<.05 and not standstill_seen:
                    standstill_seen=True
                    try:
                        leader=self.getLeader('ego',100.);row['leader_api']=leader
                        row['speed_without_traci']=self.getSpeedWithoutTraCI('ego');row['min_gap']=self.getMinGap('ego')
                        row['speed_mode']=self.getSpeedMode('ego');row['lane_change_mode']=self.getLaneChangeMode('ego')
                        if leader and leader[0]:
                            vehicle_state=next((v for v in local['vehicles'] if v.vehicle_id==leader[0]),None)
                            if vehicle_state:
                                row['leader_observed']=vehicle_state.record()
                                row['axis_bumper_gap']=vehicle_state.x-vehicle_state.length-ego.x
                    except Exception as error:row['leader_observation_error']=str(error)
                    append(folder/'first_standstill.jsonl',row)
                append(folder/'command_observations.jsonl',row)
                return result
            except Exception as exc:
                error('command',exc);return result
            finally:del frame,local
        return command
    for name in originals:setattr(VehicleDomain,name,observed(name))
    return lambda:{'errors':errors,'milestones':sorted(milestones),'last_replan':last_replan}

