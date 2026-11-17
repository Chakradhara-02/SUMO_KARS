"""Cross-check archived piecewise-quadratic trajectories against event rules."""
import argparse
import json
import sys
from pathlib import Path

from shapely import from_wkt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from kars.research.dynamics import PointState
from kars.research.knowledge import Restriction
from kars.research.trajectory import segment_valid


def event_rules(plan, condition):
    return [
        Restriction(r["kind"], from_wkt(r["shape"]), r["source"],
                    tuple(map(float, r["prohibited_velocity"])) if r["prohibited_velocity"] else None,
                    r["active"], r["protected"], r["category"], r["motion"],
                    r["reference_time"], r["acceleration"])
        for r in plan["constraints"]
        if (r["source"].split("#")[-1].startswith("lead_occupancy_") if condition.startswith("lead_braking")
            else r["category"] == "TrafficLightStopArea")
    ]


def violations(plan, rules, dt=None):
    motion = plan.get("continuous_motion")
    if motion is None:
        return None
    states = motion["states"]
    failed = set()
    for left, right, control in zip(states, states[1:], motion["controls"]):
        time, *state = left
        point = PointState.from_vector(state, time)
        interval=dt if dt is not None else right[0]-time
        failed.update(r.source for r in rules if not segment_valid(point, control, interval, [r]))
    return sorted(failed)


def compare(kars, rs, condition, dt=None):
    kars_rules, rs_rules = event_rules(kars, condition), event_rules(rs, condition)
    own = violations(rs, rs_rules,dt)
    opposite = violations(rs, kars_rules,dt)
    kars_own = violations(kars, kars_rules,dt)
    kars_opposite = violations(kars, rs_rules,dt)
    return {
        "time": kars["time"],
        "KARS_rules": len(kars_rules), "RS_rules": len(rs_rules),
        "RS_plan_against_RS": own, "RS_plan_against_KARS": opposite,
        "KARS_plan_against_RS": kars_opposite,
        "KARS_plan_against_KARS": kars_own,
        "extra_knowledge_binds": bool(opposite) if own == [] and opposite is not None else None,
        "current_frame_view_binds": bool(kars_opposite) if kars_own == [] and kars_opposite is not None else None,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("campaign")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    results = {}
    for path in sorted((ROOT/"results/raw"/args.campaign).glob("*/KARS/*/plans.json")):
        condition = path.parents[2].name
        rs_path = path.parents[2]/"RS"/path.parent.name/path.name
        if not rs_path.exists():
            continue
        kars, rs = [{p["time"]:p for p in json.loads(f.read_text())} for f in (path, rs_path)]
        spec=json.loads((path.parent/"inputs.json").read_text())["spec"]
        rows = [compare(kars[t], rs[t], condition,spec["overrides"]["dt"]) for t in sorted(kars.keys() & rs.keys())]
        applicable = [r["extra_knowledge_binds"] for r in rows if r["extra_knowledge_binds"] is not None]
        releases=[r["current_frame_view_binds"] for r in rows if r["current_frame_view_binds"] is not None]
        both=[r for r in rows if r["extra_knowledge_binds"] is not None and r["current_frame_view_binds"] is not None]
        results[condition] = {"replans":rows, "n_checkable":len(applicable), "n_binding":sum(applicable),
                              "n_release_checkable":len(releases),"n_release_binding":sum(releases),
                              "n_both_checkable":len(both),
                              "n_any_binding":sum(r["extra_knowledge_binds"] or r["current_frame_view_binds"] for r in both)}
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print({case:(row["n_binding"],row["n_checkable"]) for case,row in results.items()})


if __name__ == "__main__":
    main()
