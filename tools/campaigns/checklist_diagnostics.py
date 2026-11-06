"""Registered diagnostic windows, distinct from full-route arrival trials."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.benchmark import specs,run_worker
from tools.campaigns.common import commit,hashes,save,record
from kars.sumo_setup import binary


def native_spec(campaign):
    folder=ROOT/"docs/reproduction_20261103/partD/native_network"
    folder.mkdir(parents=True,exist_ok=True)
    net=folder/"pedestrians.net.xml"
    command=[binary("netconvert"),"--node-files",str(ROOT/"sumo/network/nodes.nod.xml"),
             "--edge-files",str(ROOT/"sumo/network/edges.edg.xml"),"--sidewalks.guess","true",
             "--crossings.guess","true","--offset.disable-normalization","true","--no-turnarounds","true",
             "--output-file",str(net)]
    result=subprocess.run(command,capture_output=True,text=True)
    (folder/"build.txt").write_text(result.stdout+result.stderr,encoding="utf-8")
    result.check_returncode()
    tree=ET.parse(net)
    lanes=tree.findall("edge[@id='in']/lane")
    drive=[n for n in lanes if n.get("allow")!="pedestrian"]
    ymin=min(float(n.get("shape").split()[0].split(",")[1])-float(n.get("width","3.2"))/2 for n in drive)
    ymax=max(float(n.get("shape").split()[0].split(",")[1])+float(n.get("width","3.2"))/2 for n in drive)
    sidewalk=tree.find("edge[@id='cross_in']/lane[@allow='pedestrian']")
    if sidewalk is None:raise RuntimeError("Generated network has no pedestrian sidewalk")
    row=next(s for s in specs(campaign,1,["static_30"]) if s["method"]=="KARS")
    row.update(condition="native_crosswalk",duration=8.)
    row["overrides"].update(network_file=str(net),scene_translation_x=370.,ego_start_speed_mps=3.,
          road_ymin=ymin,road_ymax=ymax,road_center_y=(ymin+ymax)/2,road_lanes=3,
          experiment={"kind":"crosswalk_vru","paper_scenario":True},
          native_pedestrians={"depart_pos":max(0,float(sidewalk.get("length"))-2),
                              "speed":1.4,"vehicle_lane_offset":0})
    return row


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("suite",choices=("nominal","lead_binding","distance","native"))
    parser.add_argument("--campaign")
    parser.add_argument("--workers",type=int,default=3)
    parser.add_argument("--timeout",type=float,default=300)
    args=parser.parse_args()
    campaign=args.campaign or "checklist_"+args.suite
    if args.suite=="native":
        rows=[native_spec(campaign)]
    else:
        cases=(["red_to_green_3","green_to_red_3","lead_braking_1"] if args.suite=="nominal"
               else [f"lead_braking_{i}" for i in range(1,5)] if args.suite=="lead_binding"
               else [f"{kind}_{i}" for kind,n in (("red_to_green",6),("green_to_red",4),("lead_braking",4)) for i in range(1,n+1)])
        rows=[s for s in specs(campaign,1,cases) if args.suite=="distance" or s["method"] in ("KARS","RS")]
        if args.suite=="nominal":
            rows=[s for s in rows if s["method"]=="KARS"]
            expanded=[]
            for row in rows:
                for channel in (False,True):
                    spec=deepcopy(row)
                    spec["condition"]+=("_nominal" if channel else "_perfect")
                    if channel:spec["overrides"]["infrastructure_channel"]={"delay":.2,"loss":.05,"update_hz":5.}
                    expanded.append(spec)
            rows=expanded
        if args.suite=="distance":
            expanded=[]
            for distance in (20,40,60,80,120):
                for row in rows:
                    spec=deepcopy(row)
                    spec["condition"]+=f"_distance{distance}"
                    if spec["overrides"]["experiment"]["kind"]=="lead_braking":
                        spec["overrides"].update(scene_translation_x=250.,lead_clear_gap_m=distance)
                    else:spec["overrides"]["scene_translation_x"]=396.-distance
                    expanded.append(spec)
            rows=expanded
    for row in rows:
        row.update(seed=13000,duration=8. if args.suite=="native" else 6.,
                   duration_policy="diagnostic window; never an arrival estimate")
        row["overrides"]["trial_initialization"]["background_seed"]=13000
    out=ROOT/"docs/reproduction_20261103/partD"
    save(out/(campaign+"_protocol.json"),{"command":sys.argv,"commit":commit(),"source_sha256":hashes(),
        "specs":rows,"unit":"fixed initial scene and seed, paired across methods or communication arms; replans descriptive only",
        "budget":{"slots":len(rows),"max_wall_hours":len(rows)*args.timeout/max(1,args.workers)/3600,
                  "worker_hours":len(rows)*args.timeout/3600,"workers":args.workers,"storage_budget_gb":5,
                  "ram_ceiling_fraction":.8}})
    record("Part D/preregistration","DONE",repr(sys.argv),str(out/(campaign+"_protocol.json")))
    done=[]
    with ThreadPoolExecutor(args.workers) as pool:
        for result in pool.map(lambda s:run_worker(s,args.timeout),rows):
            done.append(result)
            save(out/(campaign+"_results.json"),{"rows":done,"requested":len(rows)})
            print(result["spec"]["condition"],result["spec"]["method"],result["status"],flush=True)
    record("Part D/"+args.suite,"DONE" if all(r["status"]=="DONE" for r in done) else "CENSORED" if
           any(r["status"]=="CENSORED" for r in done) else "FAILED",repr(sys.argv),str(out/(campaign+"_results.json")))


if __name__=="__main__":main()
