"""Profile a construction route until arrival, its simulated limit, or a wall budget."""
import argparse
import cProfile
import pstats
import sys
from pathlib import Path
from threading import Timer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.campaigns import native
from tools.campaigns.benchmark import specs
from tools.campaigns.common import save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wall", type=float, default=180)
    parser.add_argument("--campaign", default="construction_profile")
    parser.add_argument("--no-profile", action="store_true")
    args = parser.parse_args()
    spec = specs(args.campaign, 1, ["construction_ngsim_small"], full_route=True)[0]
    folder = native.trial_folder(spec)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "checkpoint.json").exists():
        parser.error("choose a fresh --campaign to record a new profile")
    control = folder / "profile_control.json"
    save(control, {})
    run = native.run_simulation

    def controlled_run(*positional, **keywords):
        return run(*positional, **keywords, control_file=control)

    native.run_simulation = controlled_run
    profile = cProfile.Profile()
    timer = Timer(args.wall, save, args=(control, {"action": "stop"}))
    timer.start()
    try:
        row = native.execute(spec) if args.no_profile else profile.runcall(native.execute, spec)
    finally:
        timer.cancel()
        native.run_simulation = run
    if not args.no_profile:
        profile.dump_stats(str(folder / "route.prof"))
        with (folder / "profile.txt").open("w", encoding="utf-8") as stream:
            pstats.Stats(profile, stream=stream).strip_dirs().sort_stats("cumulative").print_stats(40)
    print({key: row.get(key) for key in ("status", "termination", "simulated_seconds", "wall_seconds")})


if __name__ == "__main__":
    main()
