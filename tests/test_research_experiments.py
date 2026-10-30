import pytest
import pandas as pd
import json
from kars.research.experiments import condition_manifest,run_manifest
from kars.research.sumo import experiment_signal_state
from kars.research.sumo import prepare_offline
from kars.simulation import run_simulation


def test_condition_matrix_matches_paper_counts_without_inventing_large_dimensions():
    rows=condition_manifest()['conditions']
    assert len([r for r in rows if r['experiment'].get('kind')=='construction'])==45
    assert {r['experiment']['switch_seconds'] for r in rows if r['experiment'].get('kind')=='red_to_green'}==set(range(1,7))
    assert {r['experiment']['switch_seconds'] for r in rows if r['experiment'].get('kind')=='green_to_red'}==set(range(1,5))
    assert {r['experiment']['onset_seconds'] for r in rows if r['experiment'].get('kind')=='lead_braking'}==set(range(1,5))
    assert all(r['status']=='BLOCKED' and r['experiment']['length'] is None for r in rows if r['experiment'].get('size')=='large')


def test_signal_switch_boundary_matches_each_declared_condition():
    for kind in ['red_to_green','green_to_red']:
        for delay in range(1,5):
            profile={'kind':kind,'switch_seconds':delay}
            before=experiment_signal_state(profile,delay-.01,6);after=experiment_signal_state(profile,delay,6)
            assert before!=after and before[2:]==after[2:]=='rrrr'


def test_blocked_baselines_never_produce_fake_measurements(tmp_path):
    result=run_manifest(tmp_path,['baseline_Frenetix'],duration=1)
    assert result[0]['status']=='BLOCKED' and 'metrics' not in result[0]
    with pytest.raises(ValueError):run_manifest(tmp_path,['not_a_condition'])


def test_native_signal_switch_matches_semantic_schedule(tmp_path):
    overrides={'dt':.2,'steps':6,'grid':.25,'experiment':{'kind':'red_to_green','switch_seconds':1}}
    cache=prepare_offline(tmp_path/'cache.json',overrides)
    metrics=run_simulation('dynamic','research',duration=1.8,output=tmp_path/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    assert metrics['planner_feasible_fraction']>0
    data=pd.read_csv(tmp_path/'run/ego.csv')
    assert set(data.loc[data.timestamp<1,'traffic_light_state'])=={'r'}
    assert set(data.loc[data.timestamp>=1,'traffic_light_state'])=={'G'}


def test_native_lead_braking_occurs_at_declared_onset_with_green_main_movement(tmp_path):
    overrides={'dt':.2,'steps':6,'grid':.25,'experiment':{'kind':'lead_braking','onset_seconds':1}}
    cache=prepare_offline(tmp_path/'cache.json',overrides)
    metrics=run_simulation('dynamic','research',duration=1.8,output=tmp_path/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    assert metrics['planner_feasible_fraction']>0
    events=json.loads((tmp_path/'run/timeline.json').read_text())
    assert next(e for e in events if e['kind']=='braking')['time']==pytest.approx(1)
    data=pd.read_csv(tmp_path/'run/traffic.csv');lead=data[data.vehicle_id=='lead']
    assert lead.loc[lead.timestamp>=1.2,'speed'].iloc[-1]<lead.loc[lead.timestamp<=1,'speed'].iloc[-1]
    assert set(lead.traffic_light_state.dropna())=={'G'}
