"""Archive the raw evidence used by the Part B checklist checkpoint."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.common import commit,record,save


def main():
    out=ROOT/"docs/reproduction_20261103/partB"
    if not (out/"CHECKPOINT.json").is_file():
        raise RuntimeError("Wait for the requested Part B checkpoint")
    names={"spec.json","inputs.json","checkpoint.json","metrics.json","status.json",
           "plans.json","trace.jsonl","ego.csv","actuation.json","fault_events.json",
           "communication_events.json","console.txt","error.txt","traffic.rou.xml",
           "background_commands.csv","manifest.json","environment.add.xml","knowledge.trig",
           "tripinfo.xml","traffic.csv"}
    archive=out/"checklist_evidence.zip"
    selected=[]
    raw=ROOT/"results/raw"
    for campaign in sorted(raw.iterdir()):
        if campaign.is_dir() and (campaign.name.startswith(("checklist_","construction_variants","route_scaling_w"))
                                  or campaign.name=="historical_reruns"):
            selected.extend(p for p in campaign.rglob("*") if p.is_file() and p.name in names)
    entries=[]
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as target:
        for path in sorted(selected):
            relative=path.relative_to(ROOT).as_posix()
            target.write(path,relative)
            entries.append({"path":relative,"bytes":path.stat().st_size,
                            "sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
        target.writestr("manifest.json",json.dumps({"commit":commit(),"command":sys.argv,"entries":entries},indent=2))
    with zipfile.ZipFile(archive) as target:
        assert target.testzip() is None
    save(out/"evidence_archive.json",{"commit":commit(),"command":sys.argv,"entry_count":len(entries),
         "archive_bytes":archive.stat().st_size,"sha256":hashlib.sha256(archive.read_bytes()).hexdigest(),
         "scope":"Raw recorded evidence; absent files are not synthesized; full source/seed/spec identities are preserved in checkpoints."})
    record("checkpoint/raw evidence","DONE","python tools/reports/checklist_archive.py",str(archive))
    print(len(entries),archive.stat().st_size)


if __name__=="__main__":main()
