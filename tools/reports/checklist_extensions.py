"""Measured optional-channel, pedestrian and fault-handling diagnostics."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.common import commit,save,record


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    out=ROOT/"docs/reproduction_20261103/partD"
    rows=[]
    fig,axes=plt.subplots(1,3,figsize=(12,3),layout="constrained")
    for ax,case in zip(axes,("red_to_green_3","green_to_red_3","lead_braking_1")):
        folders=[ROOT/f"results/raw/checklist_nominal/{case}_{arm}/KARS/13000" for arm in ("perfect","nominal")]
        frames=[pd.read_csv(folder/"ego.csv") for folder in folders]
        paired=frames[0][["timestamp","speed"]].merge(frames[1][["timestamp","speed"]],on="timestamp",suffixes=("_perfect","_nominal"))
        messages=read(folders[1]/"communication_events.json")
        metrics=[read(folder/"metrics.json") for folder in folders]
        rows.append({"condition":case,"seed":13000,
            "max_paired_speed_delta_mps":float(abs(paired.speed_perfect-paired.speed_nominal).max()),
            "messages_sent":sum(e["event"]=="sent" for e in messages),
            "messages_lost":sum(e["event"]=="lost" for e in messages),
            "messages_received":sum(e["event"]=="received" for e in messages),
            "max_used_packet_age_s":max((e["age"] for e in messages if e["event"]=="used"),default=None),
            "source_commits":[read(folder/"checkpoint.json")["commit"] for folder in folders],
            "perfect_metrics":metrics[0],"nominal_metrics":metrics[1]})
        for name,frame in zip(("perfect","nominal"),frames):
            ax.plot(frame.timestamp,frame.speed,label=name)
        ax.set(title=case,xlabel="Time (s)",ylabel="Speed (m/s)")
        ax.legend()
    figures=ROOT/"results/figures";figures.mkdir(exist_ok=True)
    fig.savefig(figures/"checklist_channel_sensitivity.png",dpi=140);plt.close(fig)
    native=ROOT/"results/raw/checklist_native_v2/native_crosswalk/KARS/13000"
    frame=pd.read_csv(native/"ego.csv");plans=read(native/"plans.json")
    pedestrians={"seed":13000,"status":read(native/"checkpoint.json")["status"],
                 "source_commit":read(native/"checkpoint.json")["commit"],
                 "native_observation_samples":int((frame.native_person_count>0).sum()),
                 "maximum_people":int(frame.native_person_count.max()),
                 "protected_pedestrian_restrictions":sum(r["protected"] and r["category"]=="Pedestrian" for p in plans for r in p["constraints"]),
                 "stand_in_used":False,"metrics":read(native/"metrics.json")}
    faults=ROOT/"results/raw/construction_variants/calibration_default/KARS/11000/fault_events.json"
    lead_motion=[]
    for onset in range(1,5):
        folder=ROOT/f"results/raw/checklist_lead_binding/lead_braking_{onset}/KARS/13000"
        observations={round(row["time"],6):row for row in
                      (json.loads(line) for line in (folder/"trace.jsonl").read_text().splitlines())}
        points=[]
        for t in (float(onset),float(onset+2)):
            if t in observations:
                lead=next(v for v in observations[t]["vehicles"] if v["vehicle_id"]=="lead")
                points.append({"time":t,"speed":lead["speed"],"x":lead["x"]})
        lead_motion.append({"onset_s":onset,"seed":13000,"observations":points,
                            "source_commit":read(folder/"checkpoint.json")["commit"]})
    result={"command":sys.argv,"commit":commit(),"channel":rows,"native_pedestrian":pedestrians,
            "lead_motion":lead_motion,
            "fault_events":read(faults) if faults.exists() else [],
            "scope":"one seed per diagnostic condition, deterministic channel seed; no full-route or population inference"}
    save(out/"extensions_summary.json",result)
    record("Part D/extension reports","DONE","python tools/reports/checklist_extensions.py",str(out/"extensions_summary.json"))
    print([(r["condition"],r["messages_lost"],r["max_paired_speed_delta_mps"]) for r in rows])
    print(pedestrians)


if __name__=="__main__":main()
