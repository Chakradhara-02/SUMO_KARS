'Independent condition workers; atomically harvest before serial runner starts.\n\nThis is process orchestration, not planner parallelism. Never replace a\nstarted condition or select results by success. All worker outcomes are kept.\n\n\nCommand: python tools/campaigns/stage2_parallel.py'
import argparse,concurrent.futures,json,os,shutil,subprocess,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]


def main(args):
    case_root=ROOT/'outputs/stage2_20261102'
    main_root=args.main.resolve();workers=args.workers.resolve()
    assert main_root.is_relative_to(case_root.resolve()) and workers.is_relative_to(case_root.resolve())
    workers.mkdir(parents=True,exist_ok=True);staging=workers/'harvest_staging';staging.mkdir(exist_ok=True)
    dispatch={'command':sys.argv,'max_workers':4,'policy':'harvest any outcome only when serial condition has not started',
              'conditions':args.conditions,'started_monotonic':time.perf_counter()}
    (workers/'dispatch.json').write_text(json.dumps(dispatch,indent=2));rows=[];started=time.perf_counter()
    def run(name):
        output=workers/name;log=workers/(name+'.log');begin=time.perf_counter()
        with log.open('w') as stream:
            result=subprocess.run([sys.executable,str(ROOT/'tools/campaigns/stage2_run.py'),'--output',str(output),
                '--conditions',name],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        source=output/name;destination=main_root/name
        row={'id':name,'exit_code':result.returncode,'worker_wall_seconds':time.perf_counter()-begin,
             'log':str(log),'harvested':False}
        if (source/'stage2_checkpoint.json').exists():
            row['worker_result']=json.loads((source/'stage2_checkpoint.json').read_text())
            if not destination.exists():
                temporary=staging/(name+'_'+uuid.uuid4().hex)
                shutil.copytree(source,temporary)
                # Both resolved move targets are generated directories inside
                # the named experiment workspace. Windows rename fails if the
                # serial runner created the destination meanwhile.
                assert temporary.resolve().parent==staging.resolve()
                assert destination.resolve().parent==main_root
                assert temporary.resolve().is_relative_to(case_root.resolve())
                assert destination.resolve().is_relative_to(case_root.resolve())
                try:temporary.rename(destination);row['harvested']=True
                except FileExistsError:row['reason']='serial run already started; preserve both outcomes'
            else:row['reason']='serial condition already started or finished; no overwrite'
        else:row['reason']='worker failed before writing a checkpoint'
        return row
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(run,name) for name in args.conditions]
        for future in concurrent.futures.as_completed(futures):
            row=future.result();rows.append(row)
            (workers/'worker_results.json').write_text(json.dumps(rows,indent=2));print(json.dumps(row),flush=True)
    (workers/'wall_clock.json').write_text(json.dumps({'wall_seconds':time.perf_counter()-started,'workers':len(rows)},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--main',type=Path,default=ROOT/'outputs/stage2_20261102/final')
    p.add_argument('--workers',type=Path,default=ROOT/'outputs/stage2_20261102/workers')
    p.add_argument('--conditions',nargs='+',required=True);main(p.parse_args())
