"""Compare the registered runtime fixtures and archive the earlier signal witness."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely import from_wkt

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "results/raw"
OUT = ROOT / "docs/reproduction_20261103/stage5"
CASES = ("static_30", "construction_ngsim_small", "red_to_green_6", "lead_braking_1")
ATOL, RTOL = 1e-7, 1e-9


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(campaign, case, method="KARS"):
    folder = RAW / campaign / case / method / "10000"
    checkpoint = read(folder / "checkpoint.json")
    plans = read(folder / "plans.json")
    ego = pd.read_csv(folder / "ego.csv")
    return checkpoint, plans, ego, {
        name: digest((folder / name).read_bytes())
        for name in ("inputs.json", "plans.json", "ego.csv", "metrics.json")
    }


def equal_numeric(a, b):
    return np.shape(a) == np.shape(b) and np.allclose(a, b, rtol=RTOL, atol=ATOL)


def stages(plans):
    keys = {key for p in plans for key in p["diagnostics"]["timings_ms"]}
    return {k: float(np.mean([p["diagnostics"]["timings_ms"][k] for p in plans
                             if k in p["diagnostics"]["timings_ms"]])) for k in sorted(keys)}


def gate(case):
    before, after = (load(campaign, case) for campaign in ("gate_control_old", "gate_control_new"))
    old, new = before[1], after[1]
    def discrete(p):
        return [p[key] for key in ("time", "chain", "raw", "emergency", "emergency_reason")]
    def plans_hash(plans):
        return digest(canonical([[sorted(map(canonical,p["constraints"])), discrete(p), p["trajectory"]]
                                 for p in plans]).encode())
    checks = {
        "canonical_restrictions": [sorted(map(canonical,p["constraints"])) for p in old]
                                  == [sorted(map(canonical,p["constraints"])) for p in new],
        "chain_cells_and_feasibility": [discrete(p) for p in old] == [discrete(p) for p in new],
        "fallback": before[2].controller_fallback.tolist() == after[2].controller_fallback.tolist(),
        "terminal": all(before[0][k] == after[0][k] for k in ("status", "arrived", "termination")),
        "trajectory_count": len(old) == len(new) and bool(old),
    }
    for a, b in zip(old, new):
        for key in ("trajectory",):
            x, y = a[key], b[key]
            same = x is None and y is None
            if x is not None and y is not None:
                same = x.keys() == y.keys() and all(equal_numeric(x[k], y[k]) for k in x)
            checks[key] = checks.get(key, True) and same
        objective = [p["research"]["trajectory_objective"] for p in (a,b)]
        residual = [(p["research"]["solver_diagnostics"] or {}).get("primal_residual") for p in (a,b)]
        for key, (x,y) in (("objective",objective),("primal_residual",residual)):
            same = x is None and y is None or x is not None and y is not None and equal_numeric(x,y)
            checks[key] = checks.get(key, True) and same
        left, right = (p["continuous_corridor"] for p in (a,b))
        same = len(left) == len(right) and all(
            x["layer"] == y["layer"] and from_wkt(x["wkt"]).equals_exact(from_wkt(y["wkt"]), ATOL, normalize=True)
            for x,y in zip(left,right))
        checks["corridor"] = checks.get("corridor", True) and same
        x, y = a["continuous_motion"], b["continuous_motion"]
        same = x is None and y is None or x is not None and y is not None and all(equal_numeric(x[k],y[k]) for k in x)
        checks["continuous_motion"] = checks.get("continuous_motion", True) and same
    checks["executed_state"] = equal_numeric(before[2][["timestamp","x","y","speed","acceleration"]],
                                            after[2][["timestamp","x","y","speed","acceleration"]])
    return {"case":case, "seed":10000, "checks":checks,
            "ordered_restrictions_equal": [p["constraints"] for p in old] == [p["constraints"] for p in new],
            "versions": [
        {"commit": row[0]["commit"], "source_sha256":row[0]["source_sha256"], "wall_seconds":row[0]["wall_seconds"],
         "simulated_seconds":row[0]["simulated_seconds"], "mean_stage_ms":stages(row[1]),
         "plan_hash":plans_hash(row[1]), "raw_sha256":row[3]} for row in (before, after)]}


def main():
    results = [gate(case) for case in CASES]
    (OUT / "runtime_equivalence.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    signal = [load("signal_windows", "red_to_green_6", method)[1] for method in ("KARS", "RS")]
    witness = [{m:{k:p[k] for k in ("time","constraints","chain","raw","trajectory")}
                for m,p in zip(("KARS","RS"), pair)} for pair in zip(*signal)
               if pair[0]["time"] == pair[1]["time"] and pair[0]["trajectory"] != pair[1]["trajectory"]]
    (OUT / "signal_selection_witness.json").write_text(json.dumps(witness, indent=2), encoding="utf-8")
    for result in results:
        print(result["case"], result["checks"])
    return int(not all(all(result["checks"].values()) for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
