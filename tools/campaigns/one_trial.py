"""Launch a matched trial. Command: python tools/campaigns/one_trial.py --help."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.campaigns.benchmark import conditions, specs
from tools.campaigns.native import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("condition", choices=[row["id"] for row in conditions()])
    parser.add_argument("--method", default="KARS", choices=("KARS","RS","ASTAR","FRENET"))
    parser.add_argument("--campaign", default="one_trial")
    parser.add_argument("--window", type=float, help="Diagnostic simulated seconds")
    parser.add_argument("--gui", action="store_true")
    parser.add_argument("--overrides", type=Path, help="JSON research settings for an explicitly labeled sensitivity")
    args = parser.parse_args()
    spec = next(s for s in specs(args.campaign,1,[args.condition],args.window is None)
                if s["method"] == args.method)
    if args.overrides:
        spec["overrides"].update(json.loads(args.overrides.read_text(encoding="utf-8-sig")))
        spec["sensitivity_overrides_file"]=str(args.overrides.resolve())
    if args.window is not None:
        if args.window <= 0:
            parser.error("--window must be positive")
        spec.update(duration=args.window, duration_policy="diagnostic window")
    if args.gui:
        spec["gui"] = True
    row = execute(spec)
    print(row["status"], row.get("termination"), row.get("error", ""))
    return int(row["status"] != "DONE")


if __name__ == "__main__":
    sys.exit(main())
