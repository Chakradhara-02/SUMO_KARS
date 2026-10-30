from dataclasses import replace
import pytest
from shapely.geometry import box
from kars.research.reachability import SubReachableSet
from kars.research.knowledge import Restriction
from kars.research.restrictions import forbidden,KINDS

@pytest.mark.parametrize('kind',KINDS)
def test_paper_prohibited_sets_accept_legal_speed_and_inactive_time(kind):
    cell=SubReachableSet(1,(0,0),box(1,7,2,8),box(-1,-.2,1,.2))
    r=Restriction(kind,box(1.5,-.5,3,.5),'test',(6,float('inf')),(1,2))
    assert forbidden(cell,1.5,r)
    assert not forbidden(cell,1.5,replace(r,region=box(10,10,11,11)))
    if kind.endswith('speed'):assert not forbidden(cell,1.5,replace(r,prohibited_velocity=(8,float('inf'))))
    if 'temporal' in kind:assert not forbidden(cell,2,r)
