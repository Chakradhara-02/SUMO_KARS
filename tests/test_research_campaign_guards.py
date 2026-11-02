import json
import pytest
from shapely.geometry import Point
from kars.research.sumo import static_knowledge,settings
from kars.research.experiments import condition_manifest,condition_duration,run_manifest


@pytest.mark.parametrize('speed',[80,60,30])
def test_experiment_effective_speed_cap_is_not_shadowed(speed):
    kg=static_knowledge({'experiment':{'kind':'static_speed','cap_mps':speed/3.6}})
    caps=[r.prohibited_velocity[0] for r in kg.restrictions()
          if r.prohibited_velocity and r.region.covers(Point(70,-4.8))]
    assert min(caps)==pytest.approx(speed/3.6)


def test_default_global_road_cap_is_explicitly_configurable():
    kg=static_knowledge({'road_speed_limit':12.})
    caps=[r.prohibited_velocity[0] for r in kg.restrictions()
          if r.prohibited_velocity and r.region.covers(Point(70,-4.8))]
    assert min(caps)==12.
    assert settings()['emergency_relax_infrastructure'] is False


def test_campaign_records_traversal_timeout_and_forces_strict_rules(tmp_path,monkeypatch):
    import kars.research.experiments as module
    condition=condition_manifest(1)['conditions'][0]
    calls=[]
    monkeypatch.setattr(module,'prepare_offline',lambda cache,overrides:cache)
    def run(*args,**kw):
        calls.append((args,kw));return {'success':0,'compliant_success':0}
    monkeypatch.setattr(module,'run_simulation',run)
    result=run_manifest(tmp_path,[condition['id']],trials=1)
    budget=condition_duration(condition)
    assert budget>8 and result[0]['duration_seconds']==budget
    args,kw=calls[0]
    assert args[3]==budget
    assert kw['config_overrides']['research_overrides']['emergency_relax_infrastructure'] is False
    recorded=json.loads((tmp_path/'conditions.json').read_text())
    assert recorded['conditions'][0]['duration_seconds']==budget
