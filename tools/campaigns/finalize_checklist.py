"""Verify, commit and package evidence after the requested Part B stop."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.campaigns.checklist_continue import run, validate
from tools.campaigns.common import hashes, record
from tools.campaigns.package_verified import package

DOC = ROOT / "docs/reproduction_20261103"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def commit_evidence(message, paths):
    paths = [str(path.relative_to(ROOT)) for path in paths]
    subprocess.run(["git", "add", "--", *paths], cwd=ROOT, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet", "--", *paths], cwd=ROOT).returncode:
        subprocess.run(["git", "commit", "--only", "-m", message, "--", *paths], cwd=ROOT, check=True)


def main():
    if git("branch", "--show-current") != "research-reproduction":
        raise RuntimeError("Final verification requires research-reproduction")
    checkpoint = json.loads((DOC / "partB/CHECKPOINT.json").read_text(encoding="utf-8"))
    if checkpoint["source_sha256"] != hashes():
        raise RuntimeError("Research source differs from the measured checkpoint")
    # The runner's final smoke marker is written only after it has archived and
    # reported the checkpoint. Its return code is checked by the launcher.
    smoke = json.loads((DOC / "stage7/smoke.json").read_text(encoding="utf-8"))
    if smoke["result"]["spec"]["campaign"] != "checklist_final_smoke" or smoke["result"]["status"] != "DONE":
        raise RuntimeError("Checkpoint smoke result is missing or unsuccessful")
    validate("partF")
    evidence = [
        DOC / "partB", DOC / "partD", DOC / "partF", DOC / "LEDGER.md", DOC / "CHECKLIST_FINAL.md",
        DOC / "stage6/COMPARISON.md", DOC / "stage6/comparison.json", DOC / "stage6/event_windows.json",
        DOC / "stage7/smoke.json", ROOT / "docs/OUTPUT_GALLERY.html",
        ROOT / "results/aggregate/historical_reruns.csv", ROOT / "results/aggregate/historical_reruns.json",
    ]
    scaling = DOC / "stage5/route_scaling.json"
    if scaling.exists():
        evidence.append(scaling)
    commit_evidence("Record KARS Part B checkpoint and measured diagnostics", evidence)
    if package(Path(sys.executable)):
        raise RuntimeError("Fresh extraction verification failed")
    run(["tools/reports/checklist_report.py"], DOC / "partF/checklist.txt")
    record("Part F/final checkpoint verification", "DONE", "python tools/campaigns/finalize_checklist.py",
           "docs/reproduction_20261103/stage7/package_verification.json")
    commit_evidence("Record fresh team ZIP verification", [
        DOC / "LEDGER.md", DOC / "CHECKLIST_FINAL.md", DOC / "partF/checklist.txt",
        DOC / "stage7/package_verification.json", DOC / "stage7/unpacked_smoke.txt",
        DOC / "stage7/unpacked_scene_probe.txt",
    ])


if __name__ == "__main__":
    main()
