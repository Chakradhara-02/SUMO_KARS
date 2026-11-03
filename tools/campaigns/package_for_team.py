"""Build and verify the team archive. Command: python tools/campaigns/package_for_team.py."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.package_verified import package

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--python',type=Path,default=Path(sys.executable));sys.exit(package(p.parse_args().python.resolve()))
