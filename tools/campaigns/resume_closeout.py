"""Wait for existing Stage 2c, then finish Stage 3. Command: python tools/campaigns/resume_closeout.py."""
import sys,time,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import record,run

def main():
    folder=ROOT/'docs/reproduction_20261103/stage2c'
    while not (folder/'javascript.txt').exists() or 'pass 90' not in (folder/'javascript.txt').read_text(encoding='utf-8',errors='replace'):
        time.sleep(5)
    run('stage2c/report',[sys.executable,'tools/reports/closeout.py'],'docs/reproduction_20261103/stage2c/report.txt')
    run('stage3/calibration',[sys.executable,'tools/probes/calibration.py'],'docs/reproduction_20261103/stage3/calibration.txt')
    run('stage3/report',[sys.executable,'tools/reports/calibration.py'],'docs/reproduction_20261103/stage3/report.txt')
    record('stage3/checkpoint','DONE','python tools/campaigns/resume_closeout.py','docs/reproduction_20261103/stage3/STAGE3.md')

if __name__=='__main__':main()
