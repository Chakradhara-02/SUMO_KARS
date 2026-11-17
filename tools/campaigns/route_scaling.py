"""Measure completed-route throughput after the representative checkpoint."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import median
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.campaigns.benchmark import run_worker, specs
from tools.campaigns.common import commit, record, save
from tools.reports.aggregate import observed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("representative", type=Path, help="Representative trial checkpoint.json")
    parser.add_argument("--campaign", default="route_scaling")
    args = parser.parse_args()
    baseline = json.loads(args.representative.read_text())
    if not observed(baseline) or baseline["termination"] not in ("arrived", "duration_limit"):
        parser.error("representative route must have an observed terminal outcome")
    worker_counts = (1, 2, 4, 8, 10)
    wall_limit = max(120., 3 * baseline["wall_seconds"])
    out = ROOT/"docs/reproduction_20261103/stage5"/f"{args.campaign}.json"
    batches = json.loads(out.read_text())["batches"] if out.exists() else []
    budget = (f"{sum(worker_counts)} slots, at most {len(worker_counts)*wall_limit/3600:.2f} batch wall hours "
              f"and {sum(worker_counts)*wall_limit/3600:.2f} worker-hours; 10 workers maximum; "
              "80% host RAM ceiling and 2 GB raw output allowance")
    record("route-scaling/preregistration", "DONE", f"{sys.argv!r}; {budget}", str(out))
    for workers in worker_counts[len(batches):]:
        stem = f"{args.campaign}_w{workers}"
        campaign = stem
        attempt = 1
        # Batch throughput needs a single uninterrupted timer. Preserve any
        # interrupted cohort's raw data and timestamp a fresh attempt.
        while (ROOT / "results/raw" / campaign).exists():
            record("route-scaling/interrupted cohort", "PARTIAL", f"Preserve {campaign}; repeat the same cohort with a fresh timer", str(out))
            attempt += 1
            campaign = f"{stem}_attempt{attempt}"
        cases = [spec for spec in specs(campaign, workers, ["construction_ngsim_small"], full_route=True)
                 if spec["method"] == "KARS"]
        record("route-scaling/cohort", "DONE", f"{campaign}: {workers} workers, same {len(cases)} planned routes, {wall_limit:.6f}s per route", str(out))
        start = time.perf_counter()
        with ThreadPoolExecutor(workers) as pool:
            rows = list(pool.map(lambda spec: run_worker(spec, wall_limit), cases))
        elapsed = time.perf_counter()-start
        completed = [r for r in rows if observed(r) and r.get("termination") in ("arrived", "duration_limit")]
        batches.append({"workers":workers, "elapsed_s":elapsed, "n_completed":len(completed),
                        "completed_per_hour":len(completed)*3600/elapsed, "rows":rows,
                        "median_completed_wall_s":median(r["wall_seconds"] for r in completed) if completed else None})
        save(out, {"commit":commit(), "pilot_wall_s":wall_limit, "budget":budget,"batches":batches})
    eligible = [r for r in batches if r["n_completed"]]
    selected = max(eligible, key=lambda r: (r["completed_per_hour"], -r["workers"])) if eligible else None
    selection = {"workers":selected["workers"],
                 "wall_s":max(120.,3*selected["median_completed_wall_s"])} if selected else None
    save(out, {"commit":commit(), "pilot_wall_s":wall_limit, "budget":budget,"batches":batches,
               "production_selection":selection})
    record("route-scaling", "DONE" if selected else "BLOCKED", repr(sys.argv), str(out))
    print(selection)


if __name__ == "__main__":
    main()
