"""Generate Part A diagnosis from archived observations and offline probes."""
import json
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    out=ROOT/"docs/reproduction_20261103/partA"
    replay=read(out/"stop_forensics.json");alternative=read(out/"alternative.json");kin=read(out/"kinematics.json")
    folder=ROOT/"results/raw/runtime_representative/construction_ngsim_small/KARS/10000"
    ego=pd.read_csv(folder/"ego.csv");actuation=read(folder/"actuation.json")
    outcome=read(folder/"checkpoint.json")
    first=replay["rows"][0];x,vx,y,vy=first["state"]
    area=next(r for r in first["restrictions"] if r["source"].endswith("#work_truck_area"))
    from shapely import from_wkt
    bounds=from_wkt(area["shape"]).bounds
    dy=y-bounds[1];ay=2.
    earliest_lateral=(vy+math.sqrt(vy*vy+2*ay*dy))/ay
    left_escape=(-vy+math.sqrt(vy*vy+2*ay*(bounds[3]-y)))/ay
    distance=bounds[0]-x
    stop_distance=vx*vx/8
    final=ego.iloc[-1]
    stationary_position=ego[ego.x == final.x].iloc[0]
    stopped=ego[(ego.speed == 0) & (ego.x == final.x)].iloc[0]
    entry=(vx-math.sqrt(vx*vx-8*distance))/4 if vx*vx>=8*distance else None
    target=next(a for a in actuation if abs(a["time"]-4)<1e-8)
    routes=ET.parse(folder/"traffic.rou.xml")
    ego_type=routes.find("vehicle[@id='ego']").get("type")
    decel=float(routes.find(f"vType[@id='{ego_type}']").get("decel"))
    summary={"command":sys.argv,"commit":commit(),"seed":10000,
             "at_4p1":{"distance_to_first_m":distance,"minimum_braking_distance_m":stop_distance,
                       "max_braking_entry_time_s":entry,"minimum_right_escape_time_s":earliest_lateral,
                       "minimum_left_escape_time_lower_bound_s":left_escape},
             "at_4p0":{"commanded_y_delta":target["requested_offset"],"observed_y_delta":target.get("observed_y_delta"),
                       "commanded_speed":target["command_speed"],"observed_next_speed":target.get("observed_next_speed"),
                       "sumo_flags":target["before"]},
             "sumo_ego_comfortable_decel_mps2":decel,"planner_ax_lower_mps2":-4.,
             "observed_stop":{"time_s":float(stopped.timestamp),"front_x_m":float(stopped.x),
                              "final_position_first_sample_s":float(stationary_position.timestamp),
                              "speed_at_first_final_position_mps":float(stationary_position.speed),
                              "overshoot_m":float(stopped.x-bounds[0]),"arrived":outcome["arrived"],
                              "collision_events":outcome["metrics"]["collision_events"],
                              "termination":outcome["termination"],"wall_seconds":outcome["wall_seconds"]},
             "alternative_higher_dp_cost":alternative["alternative_chain_cost"]>alternative["default_chain_cost"]}
    save(out/"diagnosis_summary.json",summary)
    fig,axes=plt.subplots(2,2,figsize=(10,6),layout="constrained")
    early=ego[ego.timestamp<=7]
    axes[0,0].plot(early.timestamp,early.x);axes[0,0].axhline(bounds[0],color="tab:red",label="Inflated entry")
    axes[0,0].set(ylabel="Ego front x (m)");axes[0,0].legend()
    axes[0,1].plot(early.timestamp,early.speed,label="Observed")
    axes[0,1].plot(early.timestamp,early.command_speed,label="Command")
    axes[0,1].set(ylabel="Speed (m/s)");axes[0,1].legend()
    a=pd.DataFrame(actuation);a=a[a.time<=7]
    axes[1,0].plot(early.timestamp,early.y,label="Observed")
    axes[1,0].scatter(a.time+.1,a.target_y,s=7,label="Requested next y")
    axes[1,0].axhline(bounds[1],color="tab:red");axes[1,0].set(ylabel="Lateral position (m)");axes[1,0].legend()
    axes[1,1].step(early.timestamp,early.planner_feasible,label="Feasible")
    axes[1,1].step(early.timestamp,early.controller_fallback,label="Fallback")
    axes[1,1].legend()
    for ax in axes.flat:ax.set(xlabel="Time (s)")
    fig.savefig(ROOT/"results/figures/checklist_construction_stop.png",dpi=140);plt.close(fig)
    text=f"""# Part A construction diagnosis

The replay uses the archived seed-10000 default from the 86 s route, source commit {replay['commit']}. It is an offline diagnostic. [Per-replan replay](stop_forensics.json), [derived calculations and SUMO flags](diagnosis_summary.json), [all restrictions and continuous motions](../stage5/runtime_route_evidence.zip).

The observed ego reached its final position at {stationary_position.timestamp:g} s with speed {stationary_position.speed:.6f} m/s. The first exact-zero speed sample followed at {stopped.timestamp:g} s, with the front {stopped.x-bounds[0]:.6f} m beyond the first work-area entry. The run reached its simulated limit without arrival after {outcome['wall_seconds']:.3f} wall seconds and logged {outcome['metrics']['collision_events']} collision notifications, including repeated notifications across ticks.

At 4.1 s the raw reachable graph has {first['raw_nodes']} nodes. No terminal-viable node remains. The first empty forward layer is {first['first_empty_forward_layer']}, 0.2 s after the current state. Its last candidate is rejected by both the work-area rule and the corresponding stopped-truck occupancy. From 5.1 s, those rules reject the root itself. The same condition persists at the recorded standstill replans through 85.1 s. Removing either duplicate source alone leaves the other prohibition active.

## Cause assessment

- **(a) Too late at 4.1 s.** Distance to the inflated first area is {distance:.6f} m. At the recorded vx={vx:.6f} and vy={vy:.6f} m/s, the lateral escape time is bounded below by {earliest_lateral:.6f} s to the right and {left_escape:.6f} s to the left under the acceleration bounds. The calculation ignores the lateral speed limit, which can only increase these times. Even braking at -4 reaches the obstacle boundary after {entry:.6f} s. The braking distance is {stop_distance:.6f} m. Neither lateral clearance nor a longitudinal stop can precede contact in this model.
- **(b) A feasible earlier alternative lost under the declared objective.** At the initial state, keeping the accepted longitudinal controls and setting ay=0 passes both checkers and all archived rules. Every alternative chain node belongs to the selected area corridor: {alternative['alternative_chain_inside_selected_area_corridor']}. Its viable-cell chain cost is {alternative['alternative_chain_cost']:.6f}, compared with {alternative['default_chain_cost']:.6f} for the selected chain. The alpha values remain unchanged. The counterfactual covers the first planning horizon only.
- **(c) Standstill deadlock is observed.** The current point is already inside prohibited inflated geometry. Every reachable graph contains that initial point, so increasing the horizon alone cannot restore a legal root. The default fallback requests braking with zero lateral offset.
- **(d) Execution mismatch precedes the deadlock.** At 4.0 s the requested lateral offset is {target['requested_offset']:.6f} m and the measured next displacement is {target.get('observed_y_delta',float('nan')):.6f} m. SUMO reports blocked leader/follower and overlapping flags. The requested speed is {target['command_speed']:.6f} m/s and next observed speed {target.get('observed_next_speed',float('nan')):.6f} m/s. The ego type inherits comfortable braking {decel:g} m/s² while the planner permits 4 m/s². The flags and speed traces establish failed tracking; they do not isolate every cause of the first contact.

## Geometry and kinematic scope

The representative is Table-I small geometry (6 × 3 m). In isolation, lane 2 clears both areas without changing lanes. Figure 9 instead uses two 6 × 6 m areas. The distinction matters for a two-lane-change claim.

With the current ay and vy bounds, the minimum grid-held settled 3 m shift in the probe is {kin['minimum_grid_held_single_change_s']} s. Two settled shifts cannot both fit inside the 3 s horizon. For a rolling-horizon route, verified constant-speed two-change witnesses exist at the registered speeds. The smallest tested speed is 3 m/s, not a global minimum over arbitrary maneuvers. [Kinematic definitions and witnesses](kinematics.json).

These minima require the stated lane-center settling and constant-longitudinal-speed conditions. They are not universal minimum distances when braking, partial lane overlap, other traffic or moving obstacles are allowed.

## Reconstruction variants

The fixed list is default, 60-step horizon, added 0.25 m inflation, ay bound 1.5, and validated continuation of a previous maneuver. Calibration uses seed 11000. Evaluation uses seed 12000, with the default preserved as primary. [Protocol](variants_protocol.json), [calibration](variants_calibration.json). The selected 60-step horizon and the default were both evaluated on the disjoint seed. Neither cleared the first work area; the selected variant avoided recorded collision and rule violations in this one held-out scene. See the attempt table below.
"""
    (out/"DIAGNOSIS.md").write_text(text,encoding="utf-8")
    table=[]
    for name in ("variants_calibration.json","variants_evaluation.json"):
        path=out/name
        if not path.exists():continue
        experiment=read(path)
        for trial in experiment.get("all_attempts",experiment["rows"]):
            spec=trial["spec"]
            raw=ROOT/"results/raw"/spec["campaign"]/spec["condition"]/spec["method"]/str(spec["seed"])
            if not (raw/"ego.csv").exists():
                table.append({"split":spec["split"],"variant":spec["variant"],"attempt":spec["campaign"],
                              "status":trial["status"],"simulated_seconds":trial.get("simulated_seconds")})
                continue
            frame=pd.read_csv(raw/"ego.csv")
            mask=frame[frame.road_id=="in"]
            crossings=max(0,int(mask.lane.ne(mask.lane.shift()).sum())-1)
            ego_length=read(raw/"plans.json")[0]["ego"]["length"]
            cleared=sum(float(frame.x.max())-ego_length>area["center"][0]+area["length"]/2
                        for area in spec["overrides"]["paper_construction"])
            table.append({"split":spec["split"],"variant":spec["variant"],"attempt":spec["campaign"],
                          "status":trial["status"],"simulated_seconds":trial.get("simulated_seconds"),
                          "raw_lane_boundary_crossings":crossings,"work_areas_cleared":cleared,
                          "arrived":trial.get("arrived"),"collision_events":trial.get("metrics",{}).get("collision_events"),
                          "wall_seconds":trial.get("wall_seconds"),
                          "previous_maneuver_commands":int((frame.fallback_response=="validated_previous_maneuver").sum())})
    save(out/"variants_descriptive.json",{"rows":table,
         "scope":"Area-clearance audit is descriptive and does not change the registered calibration selection. The historical two_lane_changes field means at least two raw lane-boundary crossings."})
    if table:
        with (out/"DIAGNOSIS.md").open("a",encoding="utf-8") as stream:
            keys=list(dict.fromkeys(key for row in table for key in row))
            stream.write("\n| "+" | ".join(keys)+" |\n|"+"---|"*len(keys)+"\n")
            for row in table:stream.write("| "+" | ".join(str(row.get(key,"unavailable")) for key in keys)+" |\n")
            stream.write("\nRaw lane-boundary counts can include moves across multiple lanes or returns before an obstacle. Work-area clearance is reported separately. The registered selection rule stays unchanged.\n")
    record("Part A/diagnosis report","DONE","python tools/reports/construction_diagnosis.py",str(out/"DIAGNOSIS.md"))
    print(summary["at_4p1"])


if __name__=="__main__":main()
