"""Pre-fix route and immutable projection probes; promoted to tests at Stage 6."""
import xml.etree.ElementTree as ET
from collections import Counter
from kars.research.stage2 import add_construction_actors,paper_construction_areas
from kars.research import reachability as rs
from kars.research.dynamics import PointMassModel,PointState


def test_paper_construction_replaces_legacy_placeholder_ids():
    tree=ET.ElementTree(ET.fromstring('<routes><vehicle id="ego" depart="0"/><vehicle id="work_truck" depart="0"/><vehicle id="temporary_barrier" depart="10"/></routes>'))
    add_construction_actors(tree,paper_construction_areas(),6,3.)
    assert Counter(n.get('id') for n in tree.getroot().findall('vehicle'))=={'ego':1,'work_truck':1,'temporary_barrier':1}
    assert tree.getroot().find("vehicle[@id='work_truck']").get('type')=='work_truck_paper_type'


def test_translation_cache_preserves_exact_projected_geometry_and_times():
    assert hasattr(rs,'_translated_cell'),'Immutable translation cache missing'
    rs._translated_cell.cache_clear();m=PointMassModel(.1);offline=rs.OfflineReachability.build(m,6,1.)
    a=offline.project(PointState(20,7,-4.8,0,.1),m.states);b=offline.project(PointState(20,7,-4.8,0,.3),m.states)
    assert list(a.nodes)==list(b.nodes) and list(a.edges)==list(b.edges)
    for n in a:
        first=a.nodes[n]['cell'];second=b.nodes[n]['cell']
        assert first.longitudinal.wkb==second.longitudinal.wkb and first.lateral.wkb==second.lateral.wkb
        assert b.nodes[n]['time']==.3+n[0]*.1
    assert rs._translated_cell.cache_info().hits>0
