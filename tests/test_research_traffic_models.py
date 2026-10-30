import math
import pytest
from kars.research.traffic_models import IDMParameters,idm_acceleration,mobil_decision


def test_idm_against_independently_hand_calculated_formula():
    p=IDMParameters(desired_speed=20,time_headway=1,minimum_gap=2,acceleration=2,comfortable_braking=2,exponent=4)
    # v=10, leader=8: s*=2+10+10*2/(2*sqrt(4))=17; gap=34.
    expected=2*(1-(10/20)**4-(17/34)**2)
    assert idm_acceleration(10,8,34,p)==pytest.approx(expected)
    assert idm_acceleration(20,None,parameters=p)==0
    assert idm_acceleration(0,0,2,p)==0
    assert idm_acceleration(0,None,parameters=p)==2


def test_mobil_full_politeness_and_safety_are_independent():
    decision=mobil_decision(0,4,0,2,0,-3,politeness=.5,threshold=.2)
    assert decision.net_incentive==pytest.approx(3.3) and decision.allowed
    assert not mobil_decision(0,10,0,2,0,-5,safe_braking=4).safe
    assert not mobil_decision(0,.1,threshold=.2).allowed
    # Full rule includes old-follower benefit; not the simplified website variant.
    assert mobil_decision(0,0,-2,0,0,0,politeness=1,threshold=.2).allowed


def test_traffic_model_invalid_inputs_are_not_hidden():
    with pytest.raises(ValueError):IDMParameters(time_headway=-1)
    with pytest.raises(ValueError):idm_acceleration(5,0,0)
    with pytest.raises(ValueError):mobil_decision(0,math.nan)
