"""Summarize observed progress and terminal construction evidence for a trial."""
import argparse
import json
from pathlib import Path

import pandas as pd


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    folder = args.folder
    row = read(folder/"checkpoint.json")
    ego = pd.read_csv(folder/"ego.csv")
    plans = read(folder/"plans.json")
    areas = row["spec"]["overrides"]["paper_construction"]
    first = min(area["center"][0]-area["length"]/2 for area in areas)
    inbound = ego[ego.road_id == "in"]
    lane_changes = inbound.lane.ne(inbound.lane.shift()).sum()-1 if len(inbound) else 0
    stop = ego[ego.speed < 0.1]
    def state(sample):
        plan = next((p for p in reversed(plans) if p["time"] <= sample.timestamp + 1e-8), None)
        return {"time":sample.timestamp, "x":sample.x, "y":sample.y, "speed":sample.speed,
                "front_distance_to_first_area_m":first-sample.x,
                "planner_feasible":bool(sample.planner_feasible),
                "plan_reason":plan["research"]["reason"] if plan else None,
                "requested_lateral_offset":sample.command_lateral_offset,
                "command_speed":sample.command_speed,
                "tracking_deviation":bool(sample.execution_deviation)}
    times = row.get("metrics",{}).get("planning_time_ms",[])
    result = {
        "spec":row["spec"], "commit":row["commit"], "source_sha256":row["source_sha256"],
        **{key:row.get(key) for key in ("status","termination","arrived","error","simulated_seconds","wall_seconds")},
        "first_area_boundary_x":first, "inbound_lane_transitions":int(lane_changes),
        "last_stationary_sample":state(stop.iloc[-1]) if len(stop) else None,
        "last_sample":state(ego.iloc[-1]),
        "planning_ms":pd.Series(times,dtype=float).quantile([.5,.95,.99]).to_dict() if times else {},
        "tracking_deviation_samples":row.get("metrics",{}).get("execution_deviation_samples"),
        "collision_events":row.get("metrics",{}).get("collision_events"),
    }
    args.output.write_text(json.dumps(result,indent=2), encoding="utf-8")
    print({k:v for k,v in result.items() if k not in ("spec","source_sha256")})


if __name__ == "__main__":
    main()
