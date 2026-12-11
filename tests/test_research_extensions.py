import math
from types import SimpleNamespace

import pytest
from shapely.geometry import box

from kars.research.communication import InfrastructureChannel
from kars.research.dynamics import PointState
from kars.research.knowledge import Restriction
from kars.research.safety import conservative_segment_valid,checker_for
from kars.research.trajectory import segment_valid


def test_narrow_time_speed_witness_is_rejected_by_interval_checker():
    rule=Restriction('spatial_temporal_speed',box(-1,-1,1,1),'narrow',
                     (.5,math.inf),(.5,.500000015))
    state=PointState(0,0,0,0)
    assert not segment_valid(state,(1,0),1,[rule])
    assert not conservative_segment_valid(state,(1,0),1,[rule])
    assert checker_for('legacy') is segment_valid
    assert checker_for('conservative') is conservative_segment_valid


@pytest.mark.parametrize("category",["construction","LaneMarking","TrafficLightStopArea","StopSignArea","YieldStopArea","Vehicle","Pedestrian"])
def test_interval_checker_rejects_crossings_and_accepts_separated_motion(category):
    rule=Restriction('spatial',box(.99,-.01,1.01,.01),category,category=category)
    assert not conservative_segment_valid(PointState(0,2,0,0),(0,0),1,[rule])
    assert conservative_segment_valid(PointState(0,2,1,0),(0,0),1,[rule])


def test_interval_checker_moving_accelerating_and_expired_rule():
    moving=Restriction('spatial_temporal',box(1,-.01,1.01,.01),'actor',active=(0,1),
                       motion=(-1,0),acceleration=(.5,0))
    assert not conservative_segment_valid(PointState(0,2,0,0),(0,0),1,[moving])
    assert conservative_segment_valid(PointState(0,2,0,0,time=2),(0,0),1,[moving])
    assert conservative_segment_valid(PointState(0,2,0,0),(0,0),1,[],box(-1,-1,3,1))


def test_channel_delay_update_loss_and_frame_reapplication():
    calls=[]
    knowledge=SimpleNamespace(begin_frame=lambda time:None,
                              add_signal=lambda *a,**k:calls.append(a))
    channel=InfrastructureChannel(knowledge,delay=.2,update_hz=5,loss=0,seed=1)
    channel.begin_frame(0)
    channel.add_signal('s','r')
    channel.finalize_frame()
    assert not calls
    channel.begin_frame(.1)
    channel.add_signal('s','G')  # Rate-limited update.
    channel.finalize_frame()
    assert not calls
    channel.begin_frame(.2)
    channel.finalize_frame()
    assert calls==[('s','r')]
    channel.begin_frame(.3)
    channel.finalize_frame()
    assert len(calls)==2
    dropped=InfrastructureChannel(knowledge,delay=0,loss=1,seed=1)
    dropped.begin_frame(0);dropped.add_signal('s','G');dropped.finalize_frame()
    assert len(calls)==2 and dropped.events[0]['event']=='lost'


def test_one_route_does_not_produce_a_mean_confidence_interval():
    from tools.reports.aggregate import mean_ci
    assert mean_ci([3.])=={"n_valid":1,"mean":3.,"ci95":None}
    assert mean_ci([2.,4.])["ci95"] is not None


def test_resource_budget_censors_before_launch(monkeypatch,tmp_path):
    from tools.campaigns import benchmark
    monkeypatch.setattr(benchmark,"trial_folder",lambda spec:tmp_path)
    monkeypatch.setattr(benchmark,"system_memory_fraction",lambda:.81)
    monkeypatch.setattr(benchmark,"hashes",lambda:{"fixture":"only"})
    monkeypatch.setattr(benchmark,"commit",lambda:"fixture")
    monkeypatch.setattr(benchmark.subprocess,"Popen",lambda *a,**k:pytest.fail("worker launched above RAM ceiling"))
    row=benchmark.run_worker({"duration":1},1,memory_wait_seconds=0)
    assert row["status"]=="CENSORED" and row["termination"]=="memory_limit"
    assert row["arrived"] is None


def test_early_simulator_failure_is_not_a_scientific_nonarrival():
    from tools.reports.aggregate import summarize
    result=summarize([{"status":"FAILED","termination":"simulator_failure",
                       "metrics":{"compliant_success":0,"collision_free_arrival":0}}])
    assert result["n_observed"]==0 and result["n_simulator_errors"]==1
    assert result["strict_success"]["rate"] is None
