"""Fresh fixed 30/60-step profiles. Command: python tools/probes/reprofile.py."""
import cProfile,json,pstats,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit,hashes
from tools.probes.scenes import fixture
from tools.probes.profile_research import fingerprint,stages

def main():
    out=ROOT/'docs/reproduction_20261103/stage6';rows=[]
    for n in (30,60):
        planner,state,kg,region,center,ego,_=fixture('stage6',steps=n)
        profiler=cProfile.Profile();t=time.perf_counter()
        p=profiler.runcall(planner.plan,state,kg,region,center,ego['length_m'],ego['width_m']);wall=time.perf_counter()-t
        profiler.dump_stats(str(out/f'plan_{n}.prof'))
        with (out/f'plan_{n}.txt').open('w') as stream:pstats.Stats(profiler,stream=stream).sort_stats('cumulative').print_stats(45)
        q=planner.plan(state,kg,region,center,ego['length_m'],ego['width_m'])
        rows.append({'seed':9101,'steps':n,'wall_seconds_with_profiler':wall,'stages':stages(p),'feasible':p.feasible,'reason':p.reason,
            'fingerprint':fingerprint(p),'repeat_exactly_equal':fingerprint(p)==fingerprint(q)})
    save(out/'reprofile.json',{'commit':commit(),'command':sys.argv,'source_sha256':hashes(),'runs':rows})
    record('stage6/reprofile','DONE','python tools/probes/reprofile.py',str(out/'reprofile.json'))

if __name__=='__main__':main()
