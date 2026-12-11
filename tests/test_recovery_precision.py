"""Exact numeric TriG evidence; no changes to planner equations or tolerances."""
import math
import random
import struct
from decimal import Decimal
from collections import Counter
from pathlib import Path
import json

import pytest
from rdflib import Dataset,Literal,URIRef,BNode
from rdflib.namespace import XSD
from rdflib.compare import isomorphic
from shapely.geometry import box,LineString
from kars.research.rdf_io import serialize_trig
from kars.research.knowledge import ResearchKnowledge,K
from kars.research.dynamics import PointState
from kars.research.sumo import prepare_offline,settings,model_for
from kars.research.planner import ResearchPlanner
from kars.research.costs import CostWeights
from kars.research.trajectory import TrajectoryWeights
from tools.probes.profile_research import canonical


def rulekey(r):
    return (r.kind,r.region.wkb,r.source,r.prohibited_velocity,r.active,r.protected,
            r.category,r.motion,r.reference_time,r.acceleration)


def restored_knowledge(dataset,dynamic):
    kg=ResearchKnowledge();kg.dataset=dataset;kg.static=dataset.graph(K.static)
    kg.dynamic=dataset.graph(dynamic)
    return kg


def test_binary64_and_named_default_graph_round_trip(tmp_path):
    ds=Dataset();graph=ds.graph(URIRef('urn:precision:named'));pred=URIRef('urn:precision:value')
    values=[0.,-0.,.24434510077767788,.1+.1*20,math.nextafter(.5,math.inf),
            math.nextafter(.5,-math.inf),5e-324,-5e-324,1.7976931348623157e308,
            -1.7976931348623157e308,1e-200,1e200]
    rng=random.Random(13000)
    while len(values)<1036:
        value=struct.unpack('>d',rng.getrandbits(64).to_bytes(8,'big'))[0]
        if math.isfinite(value):values.append(value)
    for index,value in enumerate(values):graph.add((URIRef('urn:precision:'+str(index)),pred,Literal(value)))
    ds.default_context.add((URIRef('urn:default'),pred,Literal('quoted \"text\"\nline',lang='en')))
    graph.add((BNode(),URIRef('urn:decimal'),Literal(Decimal('12345678901234567890.12345678901234567890'))))
    graph.add((URIRef('urn:float32'),pred,Literal(struct.unpack('>f',bytes.fromhex('3eaaaaab'))[0],datatype=XSD.float)))
    before=set(ds.quads((None,None,None,None)));out=tmp_path/'exact.trig';serialize_trig(ds,out)
    assert set(ds.quads((None,None,None,None)))==before
    read=Dataset();read.parse(out,format='trig')
    for index,value in enumerate(values):
        literal=read.graph(URIRef('urn:precision:named')).value(URIRef('urn:precision:'+str(index)),pred)
        assert literal.datatype==XSD.double
        assert struct.pack('>d',float(literal))==struct.pack('>d',value)
    assert isomorphic(graph,read.graph(graph.identifier))
    assert isomorphic(ds.default_context,read.default_context)


def test_default_rdflib_format_is_untouched_and_exact_format_catches_witness():
    ds=Dataset();g=ds.graph(K.static);s=K.precision_probe
    g.add((s,K.velocityX,Literal(.24434510077767788)))
    ordinary=Dataset();ordinary.parse(data=ds.serialize(format='trig'),format='trig')
    exact=Dataset();exact.parse(data=serialize_trig(ds),format='trig')
    assert float(ordinary.graph(K.static).value(s,K.velocityX))!=.24434510077767788
    assert struct.pack('>d',float(exact.graph(K.static).value(s,K.velocityX)))==struct.pack('>d',.24434510077767788)


def test_constraints_and_entire_scientific_plan_round_trip(tmp_path):
    kg=ResearchKnowledge();kg.add_lane_slice('test_lane',box(0,-9.6,1000,0),9.6);kg.begin_frame(.1)
    kg.add_vehicle('lead',PointState(80,.24434510077767788,-4.8,0,.1),5.486400000000001,2.1336,6,.1)
    kg.add_signal('test_signal',box(96,-10,96.1,1),'r',[(.1,2.0500000000000003,'r'),(2.0500000000000003,6.1,'G')])
    config=settings({'steps':6,'dt':.1,'grid':1.});cache=prepare_offline(tmp_path/'offline.json',config)
    planner=ResearchPlanner(cache,model_for(config),6,1.,CostWeights(*config['alpha']),TrajectoryWeights(*config['beta']),config['merge_threshold'])
    state=PointState(40,6.537045600000001,-4.8,0,.1);allowed=box(5.4864,-8.5332,1000,-1.0668);center=LineString([(0,-4.8),(1000,-4.8)])
    before_rules=kg.restrictions();before=planner.plan(state,kg,allowed,center,5.4864,2.1336)
    assert before.feasible
    out=tmp_path/'knowledge.trig';serialize_trig(kg.dataset,out);ds=Dataset();ds.parse(out,format='trig');kg2=restored_knowledge(ds,kg.dynamic.identifier)
    after_rules=kg2.restrictions();assert Counter(map(rulekey,before_rules))==Counter(map(rulekey,after_rules))
    # Ordering is a separate SPARQL property; keep the original order after
    # verifying every extracted rule, then compare all plan numbers exactly.
    from types import SimpleNamespace
    by_key={rulekey(r):r for r in after_rules}
    restored_order=[by_key[rulekey(r)] for r in before_rules]
    after=planner.plan(state,SimpleNamespace(restrictions=lambda:restored_order),allowed,center,5.4864,2.1336)
    assert canonical(before)==canonical(after)
    assert before.adjustment.rejected==after.adjustment.rejected
    if before.trajectory is not None:assert before.trajectory.controls.tobytes()==after.trajectory.controls.tobytes()


@pytest.mark.parametrize('export_scope',['all','current'])
def test_both_native_exports_keep_exact_live_constraint_values(tmp_path,monkeypatch,export_scope):
    from kars.research import sumo
    from kars.simulation import run_simulation
    from kars.models import ROOT
    observed=[];original=sumo.serialize_trig
    def capture(ds,destination):
        frames=[g.identifier for g in ds.graphs() if str(g.identifier).startswith(str(K)+'frame_')]
        dynamic=max(frames,key=lambda x:int(str(x).rsplit('_',1)[-1]))
        live=restored_knowledge(ds,dynamic).restrictions();quad_count=len(list(ds.quads((None,None,None,None))))
        result=original(ds,destination);read=Dataset();read.parse(destination,format='trig')
        restored=restored_knowledge(read,dynamic).restrictions()
        assert Counter(map(rulekey,live))==Counter(map(rulekey,restored))
        assert len(list(ds.quads((None,None,None,None))))==quad_count
        observed.append(len(live));return result
    monkeypatch.setattr(sumo,'serialize_trig',capture)
    config={'steps':6,'dt':.1,'grid':1.,'knowledge_export':export_scope,'paper_scenario':True,
            'experiment':{'kind':'red_to_green','switch_seconds':5,'paper_scenario':True},
            'synthetic_ego':{'x':456.,'speed':6.5370456,'length':5.,'width':1.8,'lane':1}}
    cache=prepare_offline(tmp_path/'offline.json',config)
    result=run_simulation('dynamic','research',seed=13000,duration=.3,output=tmp_path/'run',make_plots=False,config_overrides={'research_cache':str(cache),'research_overrides':config})
    assert result['final_time']==pytest.approx(.3) and observed and observed[0]>0
