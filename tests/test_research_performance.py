"""Independent scalar predicate oracle for the accelerated adjustment path."""
import networkx as nx
import numpy as np
import pytest
from shapely.geometry import box,Polygon,Point,LineString
from kars.research.dynamics import PointState,PointMassModel
from kars.research.reachability import OfflineReachability,SubReachableSet
from kars.research.adjustment import adjust_reachable_set
from kars.research.knowledge import Restriction
from tools.probes.research_probes import continuous_probe,semantic_probes
from tools.probes.research_sensitivity import cases
from tools.probes.profile_research import fixture,payload_fingerprint


@pytest.mark.parametrize('allowed',[box(-5,-3,20,3),
    Polygon([(-5,-3),(20,-3),(20,3),(-5,3)],holes=[[(2,-.2),(3,-.2),(3,.2),(2,.2)]]),
    box(-5,-3,2,3).union(box(4,-3,20,3)),LineString([(-5,0),(20,0)])])
def test_optimized_masks_and_graph_match_independent_exact_geometry_oracle(allowed):
    model=PointMassModel(.5);raw=OfflineReachability.build(model,4,.5).project(PointState(0,4,0,0),model.states)
    restrictions=[Restriction('spatial',box(3,-3,4,3),'obstacle'),
        Restriction('spatial_speed',box(-1,-3,8,3),'speed',(5,float('inf'))),
        Restriction('spatial_temporal',box(1,-.5,3,.5),'temporary',active=(.5,1.5)),
        Restriction('spatial_temporal_speed',box(4,-3,4.01,3),'signal',(0,float('inf')),(1,2))]
    result=adjust_reachable_set(raw,restrictions,allowed);rejected={};good=set()
    for n,d in raw.nodes(data=True):
        cell=d['cell'];reasons=[]
        for r in restrictions:
            active=not ('temporal' in r.kind) or r.active[0]<=d['time']<r.active[1]
            lo,hi=cell.longitudinal.bounds[1],cell.longitudinal.bounds[3]
            speed=not r.kind.endswith('speed') or (hi>r.prohibited_velocity[0]+1e-9 and lo<r.prohibited_velocity[1])
            blocked=active and speed and cell.position.intersects(r.region)
            k=d['layer'];i=result.layers[k].index(n)
            if blocked:reasons.append(r.source)
            # Category masks may combine multiple restrictions; this fixture
            # has one per category, so every bit has an independent oracle.
            if r.kind!='spatial':assert result.prohibited[k][r.kind][i]==blocked
        if not allowed.covers(cell.position):reasons.append('road boundary')
        if reasons:rejected[n]=reasons
        else:good.add(n)
    eligible=raw.subgraph(good);root=raw.graph['root']
    forward=(nx.descendants(eligible,root)|{root}) if root in eligible else set()
    backward=set()
    for n in eligible:
        if eligible.nodes[n]['layer']==4:backward|=nx.ancestors(eligible,n)|{n}
    expected=raw.subgraph(forward&backward)
    assert result.rejected==rejected
    assert set(result.graph)==set(expected) and set(result.graph.edges)==set(expected.edges)


def test_all_graph_only_mutations_change_extraction_and_required_plan():
    rows=semantic_probes()
    assert len(rows)==4
    assert all(r['constraint_changed'] and r['plan_changed'] for r in rows)


def test_generated_graph_exposes_continuous_state_limitation_with_independent_lp():
    result=continuous_probe()
    assert result['retained_graph_dead_ends']==0
    assert result['counterexample_found'] and result['independent_continuation_LP_status']==2
    assert result['minimum_next_x']>result['admissible_final_x_max']
    default=result['default_resolution_counterexample']
    assert default['dt']==.1 and default['grid_m']==1 and default['horizon_steps']==30
    assert default['counterexample_found'] and default['retained_graph_dead_ends']==0
    assert default['minimum_discrete_terminal_x']>default['admissible_final_x_max']


def test_sensitivity_grid_covers_joint_alpha_merge_beta_and_hypothetical_sizes():
    rows=list(cases())
    assert len(rows)==96 and len({r['id'] for r in rows})==96
    assert sum(r['family']=='alpha_merge' for r in rows)==81
    assert sum(r['family']=='construction_geometry' for r in rows)==9


def test_online_plan_never_rebuilds_offline_artifact(monkeypatch):
    planner,state,kg,allowed,center,ego,_=fixture(30)
    def forbidden_rebuild(*args,**kwargs):raise AssertionError('Offline recomputation during online solve')
    monkeypatch.setattr(OfflineReachability,'build',forbidden_rebuild)
    result=planner.plan(state,kg,allowed,center,length=ego['length_m'],width=ego['width_m'])
    assert result.feasible


def test_plan_comparison_ignores_only_unordered_constraint_rows_not_numerical_changes():
    a={'constraints':[['speed',10],['obstacle',2]],'states':[[0.,4.,0.,0.]]}
    b={'constraints':list(reversed(a['constraints'])),'states':[[0.,4.,0.,0.]]}
    assert payload_fingerprint(a)==payload_fingerprint(b)
    b['states'][0][1]+=1e-14
    assert payload_fingerprint(a)!=payload_fingerprint(b)


def test_bbox_fast_path_preserves_existing_nearly_degenerate_position_convention():
    cell=SubReachableSet(0,(0,0),box(0,0,4e-13,1),Point(0,0))
    assert cell.position_bounds==cell.position.bounds==(0.,0.,0.,0.)
    graph=nx.DiGraph();graph.graph.update(root=0,horizon=0)
    graph.add_node(0,cell=cell,layer=0,time=0)
    result=adjust_reachable_set(graph,[],box(-1,-1,0,1))
    assert cell.position.covered_by(box(-1,-1,0,1)) and set(result.graph)=={0}
