import hashlib,json
from pathlib import Path
import pytest
from tools.reports.stage2_report import verify_evidence


def test_stage2_report_rejects_changed_measurement_source(tmp_path):
    (tmp_path/'conditions.json').write_text(json.dumps({'conditions':[],
        'source_sha256':{'research_config.yaml':'invalid'}}))
    with pytest.raises(ValueError,match='Measurement source changed'):
        verify_evidence(tmp_path,[])


def test_stage2_report_rejects_replaced_raw_dataset(tmp_path):
    scene=tmp_path/'scene';scene.mkdir();raw=tmp_path/'raw.csv';raw.write_text('new raw source')
    (scene/'selection.json').write_text(json.dumps({'source_path':str(raw),
        'source_sha256':hashlib.sha256(b'previous raw source').hexdigest()}))
    (tmp_path/'conditions.json').write_text(json.dumps({'conditions':[],
        'source_sha256':{},'scene':str(scene)}))
    with pytest.raises(ValueError,match='Raw NGSIM hash changed'):
        verify_evidence(tmp_path,[])
