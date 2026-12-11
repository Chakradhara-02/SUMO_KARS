"""Recovery bookkeeping gates; no simulated outcomes are fabricated."""
import json
import pytest
from tools.campaigns import recovery_step5 as recovery
from tools.campaigns.common import save


def test_throughput_selection_counts_evaluations_not_arrivals():
    cohorts=[{'workers':1,'campaign':'one','completed_evaluations':2,'completed_evaluations_per_hour':20.,'median_observed_wall_seconds':200.,'destination_arrivals':0},
             {'workers':10,'campaign':'ten','completed_evaluations':0,'completed_evaluations_per_hour':0.,'median_observed_wall_seconds':None,'destination_arrivals':0}]
    result=recovery.selection(cohorts)
    assert result['workers']==1 and result['timeout_seconds']==600.
    assert 'not destination' in result['basis']


def test_no_measured_scaling_outcome_does_not_invent_worker_selection():
    assert recovery.selection([{'completed_evaluations':0}]) is None


def fake_folders(tmp_path,monkeypatch):
    monkeypatch.setattr(recovery,'trial_folder',lambda spec:tmp_path/spec['id'])
    monkeypatch.setattr(recovery,'hashes',lambda:{'fixture':'source'})


def test_censored_checkpoints_are_preserved_as_terminal_attempts(tmp_path,monkeypatch):
    fake_folders(tmp_path,monkeypatch);spec={'id':'done'};missing={'id':'pending'}
    row={'spec':spec,'source_sha256':{'fixture':'source'},'status':'CENSORED','termination':'memory_limit','metrics':None}
    save(tmp_path/'done/checkpoint.json',row)
    assert recovery.pending([spec,missing])==[missing]
    assert recovery.terminal_rows([spec,missing])==[row]
    assert not recovery.observed(row)


def test_source_drift_is_rejected_before_reusing_checkpoint(tmp_path,monkeypatch):
    fake_folders(tmp_path,monkeypatch);spec={'id':'done'}
    save(tmp_path/'done/checkpoint.json',{'spec':spec,'source_sha256':{'other':'source'}})
    with pytest.raises(RuntimeError,match='identity drift'):recovery.terminal_rows([spec])


def test_budget_stop_leaves_unstarted_trials_pending(tmp_path,monkeypatch):
    fake_folders(tmp_path,monkeypatch);monkeypatch.setattr(recovery,'source_identity',lambda:{})
    run=recovery.Recovery(tmp_path/'audit',{'tag':'fixture','source':{}},1)
    monkeypatch.setattr(run,'remaining',lambda:0.)
    def forbidden(*args,**kwargs):raise AssertionError('Worker must not launch')
    monkeypatch.setattr(recovery,'run_worker',forbidden)
    result=run.batch('distance',[{'id':'one'},{'id':'two'}],1,300)
    assert result['pending']==2 and result['terminal']==0
    assert result['stop_reason']=='wall_budget_before_launch'


def test_preflight_ram_censor_stops_the_unstarted_cascade(tmp_path,monkeypatch):
    fake_folders(tmp_path,monkeypatch);monkeypatch.setattr(recovery,'source_identity',lambda:{})
    run=recovery.Recovery(tmp_path/'audit',{'tag':'fixture','source':{}},1)
    monkeypatch.setattr(run,'gate',lambda limit:True);calls=[]
    def censored(spec,*args,**kwargs):
        calls.append(spec);row={'spec':spec,'source_sha256':{'fixture':'source'},'status':'CENSORED','termination':'memory_limit','worker_launched':False}
        save(tmp_path/spec['id']/'checkpoint.json',row);return row
    monkeypatch.setattr(recovery,'run_worker',censored)
    result=run.batch('distance',[{'id':str(i),'condition':'fixture','method':'KARS','seed':i} for i in range(5)],1,300)
    assert len(calls)==1 and result['pending']==4 and result['terminal']==1
    assert result['stop_reason']=='ram_unavailable_before_launch'


def test_unexpected_worker_error_halts_new_launches(tmp_path,monkeypatch):
    fake_folders(tmp_path,monkeypatch);monkeypatch.setattr(recovery,'source_identity',lambda:{})
    run=recovery.Recovery(tmp_path/'audit',{'tag':'fixture','source':{}},1)
    monkeypatch.setattr(run,'gate',lambda limit:True);calls=[]
    def failed(spec,*args,**kwargs):
        calls.append(spec);row={'spec':spec,'source_sha256':{'fixture':'source'},'status':'FAILED','termination':'worker_error'}
        save(tmp_path/spec['id']/'checkpoint.json',row);return row
    monkeypatch.setattr(recovery,'run_worker',failed)
    result=run.batch('distance',[{'id':str(i),'condition':'fixture','method':'KARS','seed':i} for i in range(3)],1,300)
    assert len(calls)==1 and result['pending']==2
    assert result['stop_reason']=='unexpected_worker_error'


def test_checkpoint_tuple_list_json_round_trip_keeps_identical_spec(tmp_path,monkeypatch):
    fake_folders(tmp_path,monkeypatch);spec={'id':'done','center':(1.,2.)}
    save(tmp_path/'done/checkpoint.json',{'spec':spec,'source_sha256':{'fixture':'source'},'status':'CENSORED','termination':'wall_timeout'})
    rows=recovery.terminal_rows([spec])
    assert len(rows)==1 and rows[0]['spec']['center']==[1.,2.]


@pytest.mark.parametrize('reason',['unexpected_worker_error','ram_unavailable_before_launch'])
def test_existing_stop_reason_blocks_initial_batch_launch(tmp_path,monkeypatch,reason):
    fake_folders(tmp_path,monkeypatch)
    run=recovery.Recovery(tmp_path/'audit',{'tag':'fixture','source':{}},1)
    run.reason=reason
    def forbidden(*args,**kwargs):raise AssertionError('Worker must not launch')
    monkeypatch.setattr(recovery,'run_worker',forbidden)
    result=run.batch('later',[{'id':'pending'}],1,300)
    assert result['pending']==1 and result['stop_reason']==reason


@pytest.mark.parametrize('reason',['unexpected_worker_error','ram_unavailable_before_launch'])
def test_last_scaling_cohort_stop_does_not_enter_history(tmp_path,monkeypatch,reason):
    fake_folders(tmp_path,monkeypatch)
    cohorts=[{'workers':w,'campaign':'w'+str(w),'specs':[{'id':'w'+str(w)}],'timeout_seconds':120} for w in (1,2,4,8,10)]
    run=recovery.Recovery(tmp_path/'audit',{'tag':'fixture','source':{},'scaling':cohorts},1)
    for cohort in cohorts[:-1]:
        save(run.output/('scaling_w'+str(cohort['workers'])+'_summary.json'),{
            'workers':cohort['workers'],'campaign':cohort['campaign'],'completed_evaluations':1,
            'completed_evaluations_per_hour':1.,'median_observed_wall_seconds':100.})
    calls=[];checkpoints=[]
    def batch(name,*args):
        calls.append(name);run.reason=reason
        return {'pending':0,'rows':[],'elapsed_seconds_this_batch':1.}
    monkeypatch.setattr(run,'batch',batch)
    monkeypatch.setattr(run,'checkpoint',lambda *args,**kwargs:checkpoints.append((args,kwargs)))
    run.run()
    assert calls==['scaling_w10']
    assert checkpoints==[(('partB',False),{'reason':reason})]
