"""Write requested five-trial designs and explicit unexecuted result tables."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.campaigns.benchmark import conditions,specs
from tools.campaigns.common import save,record,commit,hashes
from tools.reports.aggregate import main as aggregate


def main():
    cases=conditions()
    for campaign,selected in (
        ("primary5",[c["id"] for c in cases if c["kind"]!="construction"]),
        ("ngsim5",[c["id"] for c in cases if c.get("source")=="ngsim"]),
    ):
        rows=specs(campaign,5,selected,full_route=True)
        out=ROOT/f"docs/reproduction_20261103/stage5/{campaign}_protocol.json"
        save(out,{"commit":commit(),"command":sys.argv,"source_sha256":hashes(),"specs":rows,
                  "trials_per_cell_requested":5,"pending_design_only":True,
                  "launch_gate":"Part B checkpoint, resource estimate and explicit registered runtime rule",
                  "unit":"matched route/seed on a reconstructed initial scene; conditional scene scope",
                  "reference_design":"340 static/signal/braking slots plus 80 NGSIM construction slots = 420. C3 is the separate construction report, with no duplicate independent trials."})
        aggregate(campaign)
        record("Part C/unexecuted design","DONE","python tools/reports/pending_campaigns.py",str(out))
        print(campaign,len(rows))


if __name__=="__main__":main()
