"""Report held-out plan results without published targets. Command: python tools/reports/calibration.py."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import record

def main():
    out=ROOT/'docs/reproduction_20261103/stage3';data=json.loads((out/'results.json').read_text());selection=json.loads((out/'selection.json').read_text())
    text='# Stage 3: unspecified parameters and held-out sensitivity\n\nAll results were measured in this run. The ledger pre-registers candidate values, selection rule and disjoint scene splits before measurements. See PARAMETERS.md/inventory.json for paper/reconstruction/default sources, both Eq.29 readings, ambiguous sizes, motion/traffic/forecast and numerical choices.\n\n'
    text+=f"Measured {len(data['calibration'])} settings, each on seeds 9101/9102 and first-obstacle centers 132/136 m. Calibration rank: highest validated finite-horizon feasibility count, then lowest mean planned longitudinal acceleration RMS, then lexical config JSON. No published number appears in the criterion. This is plan-only calibration, not an estimate of strict arrival success. Selected configuration (tuned):\n\n```json\n{json.dumps(selection['selected']['config'],indent=2)}\n```\n\n"
    text+='The following EVALUATION scenes were never used for selection: seeds 9201/9202, centers 130/138 m. Default and calibrated settings are evaluated once each.\n\n| Setting | Seed | Center | Valid trajectory | Planned ax RMS | Terminal [x,vx,y,vy] |\n|---|---:|---:|---|---:|---|\n'
    for r in data['evaluation']:text+=f"| {r['setting']} | {r['seed']} | {r['center']} | {r['feasible']} | {r['ax_rms']} | {r['terminal']} |\n"
    text+='\n## Construction dimension readings\n\n| Dimensions (m) | Valid trajectory | Planned ax RMS |\n|---|---|---:|\n'
    for r in data['geometry_readings']:text+=f"| {r['dimensions']} | {r['feasible']} | {r['ax_rms']} |\n"
    text+='\nThe 10x4.5 and 12x3 readings are hypotheses. Neither is designated the paper\'s large size. Table I\'s repeated 6x3 entry is preserved as ambiguous. All finite-horizon feasibility results are distinct from closed-loop success; campaign results use the frozen untuned default unless explicitly labelled otherwise. The tuned configuration is not silently applied to later paper comparisons. Full tests are logged adjacent; source/command/commit metadata are in protocol.json and the ledger.\n'
    (out/'STAGE3.md').write_text(text,encoding='utf-8');record('stage3/report','DONE','python tools/reports/calibration.py',str(out/'STAGE3.md'))

if __name__=='__main__':main()
