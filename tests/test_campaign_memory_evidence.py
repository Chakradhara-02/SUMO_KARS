import json,os,subprocess,sys
import pytest
from tools.campaigns import resources


def test_sampler_failure_is_explicit_and_never_changes_worker_control(tmp_path,monkeypatch):
    def unavailable(pid):raise OSError('fixture access failure')
    monkeypatch.setattr(resources,'process_tree_memory',unavailable)
    recorder=resources.MemoryRecorder(tmp_path,123);recorder.sample(1.,.79)
    result=recorder.summary()
    assert result['samples_saved']==0 and result['incomplete_or_failed_samples']==1
    assert result['peak_tree_private_commit_sum_bytes'] is None
    assert result['sampler_errors']==['OSError: fixture access failure']


def test_partial_samples_retain_scope_and_peak_memory(tmp_path,monkeypatch):
    values=iter([{'supported':True,'complete':True,'working_set_sum_bytes':12,'private_commit_sum_bytes':20},
                 {'supported':True,'complete':False,'working_set_sum_bytes':10,'private_commit_sum_bytes':25,'errors':['child exited']}])
    monkeypatch.setattr(resources,'process_tree_memory',lambda pid:next(values))
    recorder=resources.MemoryRecorder(tmp_path,123);recorder.sample(1.,.7);recorder.sample(2.,.8)
    result=recorder.summary();rows=[json.loads(line) for line in recorder.file.read_text().splitlines()]
    assert result['samples_saved']==2 and result['incomplete_or_failed_samples']==1
    assert result['peak_tree_working_set_sum_bytes']==12 and result['peak_tree_private_commit_sum_bytes']==25
    assert rows[1]['host_memory_fraction']==.8 and rows[1]['errors']==['child exited']


@pytest.mark.skipif(os.name!='nt',reason='Windows process memory API')
def test_windows_sampler_reads_only_the_owned_root_and_its_descendants():
    result=resources.process_tree_memory(os.getpid())
    assert result['supported'] and result['complete']
    root=next(p for p in result['processes'] if p['pid']==os.getpid())
    assert root['working_set_bytes']>0 and root['private_commit_bytes']>0
    assert result['working_set_sum_bytes']>=root['working_set_bytes']


@pytest.mark.skipif(os.name!='nt',reason='Windows process tree API')
def test_worker_tree_includes_child_and_excludes_an_unrelated_sibling():
    from tools.campaigns.benchmark import _terminate_worker
    child_code="import subprocess,sys,time; p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); print(p.pid,flush=True); time.sleep(30)"
    worker=subprocess.Popen([sys.executable,'-c',child_code],stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
    sibling=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'],creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        child_pid=int(worker.stdout.readline())
        result=resources.process_tree_memory(worker.pid)
        pids={p['pid'] for p in result['processes']}
        assert result['complete'] and {worker.pid,child_pid}<=pids
        assert sibling.pid not in pids and sibling.poll() is None
    finally:
        _terminate_worker(worker)
        if sibling.poll() is None:sibling.kill()
        sibling.wait(timeout=5)
