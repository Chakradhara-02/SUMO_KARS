from datetime import timedelta
from types import SimpleNamespace
import json
import networkx as nx
import numpy as np
import pytest
from tools.campaigns import checkpoint_two_hour as checkpoint
from tools.probes import checkpoint_observe as observe


def test_wall_kills_partition_as_censored_not_failed():
    assert checkpoint.category({'status':'CENSORED','termination':'trial_wall_limit'})=='censored'
    assert checkpoint.category({'status':'FAILED','termination':'duration_limit','metrics':{'arrived':0}})=='completed'
    assert checkpoint.category({'status':'FAILED','termination':'worker_error'})=='error'


@pytest.mark.parametrize('memory,expected',[(.84,True),(.85,True),(.850001,False)])
def test_user_host_ceiling_is85_percent(tmp_path,monkeypatch,memory,expected):
    monkeypatch.setattr(checkpoint,'identity',lambda:{})
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:memory)
    run=checkpoint.Checkpoint(tmp_path,{'source':{}},checkpoint.utc()+timedelta(hours=2))
    assert run.gate()==expected
    if not expected:assert run.reason=='host_memory_limit'


def test_utc_deadline_prevents_new_launches(tmp_path,monkeypatch):
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:.5)
    run=checkpoint.Checkpoint(tmp_path,{},checkpoint.utc()+timedelta(seconds=3))
    assert not run.gate() and run.reason=='checkpoint_wall_limit'


def test_forced_wall_stop_is_saved_as_censored(tmp_path,monkeypatch):
    class Process:
        pid=99999999
        returncode=None
        def poll(self):return self.returncode
    process=Process()
    monkeypatch.setattr(checkpoint,'trial_folder',lambda spec:tmp_path/'trial')
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:.5)
    monkeypatch.setattr(checkpoint,'hashes',lambda:{})
    monkeypatch.setattr(checkpoint.subprocess,'Popen',lambda *a,**k:process)
    monkeypatch.setattr(checkpoint,'_terminate_worker',lambda p:setattr(p,'returncode',-9))
    monkeypatch.setattr(checkpoint,'MemoryRecorder',lambda *a:SimpleNamespace(sample=lambda *a:None,summary=lambda:{}))
    run=checkpoint.Checkpoint(tmp_path,{'head':'fixture','environment':{},'source':{'harness':{}}},checkpoint.utc()-timedelta(seconds=1))
    row=run.worker({'duration':86},10)
    assert row['status']=='CENSORED' and row['termination']=='checkpoint_wall_limit'
    assert row['forced_termination'] and checkpoint.category(row)=='censored'


def test_container_size_handles_shared_objects_and_cycles():
    shared=[1,2];value=[shared,shared];value.append(value)
    assert observe.container_size(value)>0
    assert observe.container_size(value)<observe.container_size([shared,[1,2],[]])+100


def test_observers_preserve_snapshot_and_command_identity(tmp_path,monkeypatch):
    from kars.research import sumo
    from traci._vehicle import VehicleDomain
    sentinel=object();calls=[]
    monkeypatch.setattr(sumo,'_snapshot',lambda *a,**k:sentinel)
    def speed(self,*args,**kwargs):calls.append((args,kwargs));return sentinel
    monkeypatch.setattr(VehicleDomain,'setSpeed',speed)
    monkeypatch.setattr(VehicleDomain,'changeSublane',speed)
    summary=observe.install(tmp_path)
    raw=nx.DiGraph();raw.graph['horizon']=1;adjusted=nx.DiGraph();adjusted.add_node(1,layer=1)
    plan=SimpleNamespace(raw=raw,adjustment=SimpleNamespace(graph=adjusted,viable=[np.array([True]),np.array([True])],rejected={},failure=False),
                         restrictions=[],feasible=True,reason='fixture',search=None,
                         trajectory=SimpleNamespace(objective=0.,states=[],controls=np.empty((0,2))))
    state=SimpleNamespace(time=4.1,vx=2,vector=lambda:np.array([1.,2.,3.,0.]))
    ego=SimpleNamespace(speed=2.,record=lambda:{'x':1,'speed':2})
    kg=SimpleNamespace(dataset=SimpleNamespace(graphs=lambda:[]),dynamic={},static={},queries=[])
    assert sumo._snapshot(plan,state,ego,kg) is sentinel
    def run_research():
        now=4.1;fallback=False;fallback_source='safe_stop_request';entry={}
        # Keep the observed state/ego in the actual caller locals.
        state_local=state;ego_local=ego
        locals()['state']=state_local;locals()['ego']=ego_local
        return VehicleDomain.setSpeed(None,vehID='ego',speed=.7)
    assert run_research() is sentinel and calls==[((),{'vehID':'ego','speed':.7})]
    assert not summary()['errors']
    assert (tmp_path/'replan_observations.jsonl').exists()
    assert json.loads((tmp_path/'replan_observations.jsonl').read_text().splitlines()[0])['last_viable_cells_removed_by'] is None
