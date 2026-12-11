from datetime import datetime,timezone,timedelta
import json,time
from tools.campaigns import checkpoint_two_hour as checkpoint


def case(tmp_path,monkeypatch):
    source={'science':{},'harness':{}}
    monkeypatch.setattr(checkpoint,'identity',lambda:source)
    monkeypatch.setattr(checkpoint,'hashes',lambda:{})
    monkeypatch.setattr(checkpoint,'commit',lambda:'fixture')
    monkeypatch.setattr(checkpoint,'trial_folder',lambda spec:tmp_path/spec['id'])
    return checkpoint.Checkpoint(tmp_path,{'source':source,'deadline_utc':(datetime.now(timezone.utc)+timedelta(hours=2)).isoformat()})


def test_user_threshold_is_strictly_above85_and_blocks_new_launch(tmp_path,monkeypatch):
    run=case(tmp_path,monkeypatch)
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:.85)
    assert run.gate()
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:.85001)
    assert not run.gate() and run.stop=='host_ram_above_85_percent'


def test_existing_error_prevents_batch_submissions(tmp_path,monkeypatch):
    run=case(tmp_path,monkeypatch);run.stop='unexpected_worker_error'
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:.5)
    def forbidden(*args,**kwargs):raise AssertionError('No worker launch allowed')
    monkeypatch.setattr(run,'worker',forbidden)
    result=run.batch('fixture',[{'id':'a'}],1,10)
    assert result['pending']==1 and result['terminal']==0


def test_wall_stop_is_censored_and_does_not_invent_driving_metrics(tmp_path,monkeypatch):
    case(tmp_path,monkeypatch)
    row=checkpoint.censor({'id':'a'},'checkpoint_wall_limit',time.perf_counter(),12.)
    assert row['status']=='CENSORED' and row['termination']=='checkpoint_wall_limit'
    assert row['simulated_seconds']==12. and row['arrived'] is None and 'metrics' not in row


def test_deadline_blocks_new_work_before_execution(tmp_path,monkeypatch):
    run=case(tmp_path,monkeypatch);run.deadline=time.time()-1
    monkeypatch.setattr(checkpoint,'system_memory_fraction',lambda:.5)
    assert not run.gate() and run.stop=='two_hour_deadline'
