"""Run one registered fixture, optionally with the baseline computation."""
import argparse
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from kars.research import knowledge, sumo
from tools.campaigns.benchmark import specs
from tools.campaigns.native import execute


def install_baseline(revision):
    def old_module(name):
        source = subprocess.check_output(["git", "show", f"{revision}:kars/research/{name}.py"], cwd=ROOT)
        module = types.ModuleType(f"kars.research._baseline_{name}")
        module.__file__ = str(ROOT / f"kars/research/{name}.py")
        sys.modules[module.__name__] = module
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        return module

    old_knowledge = old_module("knowledge")
    knowledge.ResearchKnowledge.query = old_knowledge.ResearchKnowledge.query
    knowledge.ResearchKnowledge.restrictions = old_knowledge.ResearchKnowledge.restrictions
    old_sumo = old_module("sumo")
    # Keep identical evidence instrumentation in both runs.
    old_sumo._snapshot = sumo._snapshot
    sumo.run_research = old_sumo.run_research


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("campaign")
    parser.add_argument("--baseline-revision")
    args = parser.parse_args()
    if args.baseline_revision:
        install_baseline(args.baseline_revision)
    spec = next(s for s in specs(args.campaign, 1, [args.case]) if s["method"] == "KARS")
    spec.update(duration=2, baseline_revision=args.baseline_revision)
    row = execute(spec)
    print(args.case, row["status"], row["wall_seconds"])
    return int(row["status"] != "DONE")


if __name__ == "__main__":
    sys.exit(main())
