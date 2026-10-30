import json
import pytest
from kars.models import load_config
from kars.simulation import run_simulation
from kars.research.sumo import prepare_offline,outcome_flags


@pytest.mark.parametrize('scenario',['static','semi_dynamic','dynamic'])
def test_actual_sumo_executes_research_pipeline_and_records_separate_outcomes(tmp_path,scenario):
    cache=tmp_path/'offline.json';overrides={'dt':.2,'steps':6,'grid':.25}
    prepare_offline(cache,overrides)
    result=run_simulation(scenario,'research',seed=1211,duration=2,output=tmp_path/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    plans=json.loads((tmp_path/'run/plans.json').read_text())
    assert plans and all(p['research']['offline_required'] for p in plans)
    assert any(set(p['research']['timings_ms'])=={'knowledge','projection','adjustment','areas','corridors','dp','merging','sqp'} for p in plans)
    assert result['collision_events']==0 and result['planner_feasible_fraction']>0
    assert result['arrived']==result['success']==result['compliant_success']==0
    assert result['exact_paper_reproduction'] is False
    assert 'controller_intervention_samples' in result and 'execution_deviation_samples' in result
    assert (tmp_path/'run/knowledge.trig').is_file()


def test_unimplemented_research_iot_impairment_fails_explicitly(tmp_path):
    with pytest.raises(ValueError,match='perfect semantic observations'):
        run_simulation('static','research',duration=1,delay=1,output=tmp_path,make_plots=False)


def test_arrival_collision_avoidance_and_compliance_are_distinct_outcomes():
    result=outcome_flags(True,0,1)
    assert result['collision_free_arrival']==1 and result['compliant_success']==0
    assert outcome_flags(False,0,0)['compliant_success']==0
    assert outcome_flags(True,1,0)['compliant_success']==0
    assert outcome_flags(True,0,0)['compliant_success']==1
