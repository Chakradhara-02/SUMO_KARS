"""Regenerate the native research cache without rebuilding the road network.

Command: python tools/probes/build_research_cache.py [--steps N] [--output PATH]
"""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.sumo import prepare_offline

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--steps',type=int);parser.add_argument('--output',type=Path)
    args=parser.parse_args();print(prepare_offline(args.output,{'steps':args.steps} if args.steps is not None else None))
