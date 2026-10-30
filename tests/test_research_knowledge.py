import pytest
from rdflib import Literal,RDF,OWL
from shapely.geometry import box
from kars.research.knowledge import ResearchKnowledge,K,GEO


def scene():
    kg=ResearchKnowledge();kg.add_lane_slice('slice',box(0,-2,20,2),4)
    return kg


def test_graph_only_speed_fact_mutation_changes_derived_restriction():
    kg=scene();kg.add_speed_zone('limit',box(0,-3,25,3),8)
    assert kg.restrictions()[0].prohibited_velocity==(8,float('inf'))
    kg.static.set((K.limit,K.hasSpeedLimitValue,Literal(2.)))
    assert kg.restrictions()[0].prohibited_velocity==(2,float('inf'))
    assert not list(kg.static.subjects(RDF.type,K.Constraint))
    assert any('geof:sfWithin' in q for q in kg.queries)


def test_graph_geometry_controls_relevance_and_containment_query():
    kg=scene();kg.add_speed_zone('limit',box(100,-3,125,3),8)
    assert not kg.restrictions()
    geometry=kg.static.value(K.limit,K.hasBoundary)
    kg.static.set((geometry,GEO.asWKT,Literal(box(0,-3,25,3).wkt,datatype=GEO.wktLiteral)))
    assert len(kg.restrictions())==1


def test_dynamic_scene_history_does_not_leak_old_obstacles():
    kg=scene();kg.begin_frame(1);kg.add_obstacle('car',box(5,-1,10,1),category='passenger')
    old=kg.current
    restriction=kg.restrictions()[0];assert restriction.protected and restriction.category=='PassengerVehicle'
    kg.begin_frame(2);assert not kg.restrictions()
    assert kg.dynamic.value(kg.current,K.previousFrame)==old
    assert len(kg.dataset.graph(old))>0


def test_signal_schedule_and_timed_spatial_restriction():
    kg=scene();kg.add_signal('signal',box(10,-2,11,2),'r',[(0,2,'r'),(2,5,'g'),(5,6,'y')])
    kg.add_obstacle('works',box(5,0,8,1),(3,4))
    restrictions=kg.restrictions()
    assert sorted(r.active for r in restrictions if r.kind=='spatial_temporal_speed')==[(0,2),(5,6)]
    assert any(r.kind=='spatial_temporal' and r.active==(3,4) for r in restrictions)


def test_required_ontology_classes_and_formal_definitions_present():
    kg=scene()
    for name in ['Vehicle','Lane','LaneSlice','StopArea','Walkway','PedCrossing','Intersection','TrafficLight','RoadBlock','SpeedLimitZone']:
        assert (K[name],RDF.type,OWL.Class) in kg.static
        assert kg.static.value(K[name],OWL.equivalentClass) is not None


def test_semantic_geometry_and_time_validation():
    kg=scene()
    with pytest.raises(ValueError):kg.add_speed_zone('bad',box(0,0,1,1),-1)
    with pytest.raises(ValueError):kg.add_obstacle('bad',box(0,0,1,1),(2,1))


def test_graph_phase_color_and_time_edits_never_reuse_stale_stop_restrictions():
    kg=scene();kg.add_signal('light',box(10,-2,11,2),'G',[(0,2,'G')])
    assert not kg.restrictions()
    kg.dynamic.set((K.light_phase_0,K.hasCurrentColor,Literal('r')))
    assert kg.restrictions()[0].active==(0,2)
    kg.dynamic.set((K.light_phase_0,K.begin,Literal(1.)))
    assert kg.restrictions()[0].active==(1,2)
    kg.dynamic.set((K.light_phase_0,K.hasCurrentColor,Literal('G')))
    assert not kg.restrictions()
