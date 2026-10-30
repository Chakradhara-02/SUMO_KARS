import json
import pytest
from kars.models import load_config
from kars.simulation import run_simulation
from kars.research.sumo import prepare_offline,outcome_flags
from kars.research.sumo import supported_rule_violation
from kars.research.dynamics import PointState
from kars.research.knowledge import Restriction
from shapely.geometry import box


@pytest.mark.parametrize('scenario',['static','semi_dynamic','dynamic'])
def test_actual_sumo_executes_research_pipeline_and_records_separate_outcomes(tmp_path,scenario):
    cache=tmp_path/'offline.json';overrides={'dt':.2,'steps':6,'grid':.25}
    prepare_offline(cache,overrides)
    result=run_simulation(scenario,'research',seed=1211,duration=2,output=tmp_path/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    plans=json.loads((tmp_path/'run/plans.json').read_text())
    assert plans and all(p['research']['offline_required'] for p in plans)
    assert any({'knowledge','projection','adjustment','areas','corridors','dp','merging','sqp'}<=set(p['research']['timings_ms']) for p in plans)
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


def test_measured_marking_and_between_frame_stop_line_crossing_are_counted():
    current=PointState(10,8,-4.8,0,1)
    marking=Restriction('spatial',box(5,-5,20,-4.9),'solid',category='LaneMarking')
    assert supported_rule_violation(current,5,1.8,[marking])
    previous=PointState(9,8,-4.8,0,.9)
    signal=Restriction('spatial_temporal_speed',box(9.4,-9.6,9.5,0),'red',(0,float('inf')),(0,2),category='TrafficLightStopArea')
    assert supported_rule_violation(current,5,1.8,[],previous,[signal])


def test_native_background_uses_actual_idm_mobil_commands(tmp_path):
    overrides={'dt':.2,'steps':6,'grid':.25}
    cache=prepare_offline(tmp_path/'cache.json',overrides)
    result=run_simulation('static','research',duration=2.6,output=tmp_path/'run',make_plots=False,
        config_overrides={'research_cache':str(cache),'research_overrides':overrides})
    assert result['background_model_commands']>0
    assert (tmp_path/'run/background_commands.csv').stat().st_size>0
