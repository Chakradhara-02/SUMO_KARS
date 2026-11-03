"""Build committed team ZIP and exercise fresh extraction. Command: python tools/campaigns/package_for_team.py."""
import argparse,hashlib,json,subprocess,sys,time,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit


def package(python):
    out=ROOT/'docs/reproduction_20261103/stage7';out.mkdir(parents=True,exist_ok=True);revision=commit()
    archive=out/'SUMO_KARS_Team_Project.zip'
    subprocess.run(['git','archive','--format=zip','--prefix=SUMO_KARS/',f'--output={archive}',revision],cwd=ROOT,check=True)
    with zipfile.ZipFile(archive,'a') as z:z.writestr('SUMO_KARS/BUILD_COMMIT.txt',revision+'\n')
    extraction=(out/'.package_check'/f'{revision[:8]}_{time.time_ns()}').resolve();extraction.mkdir(parents=True)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        names=z.namelist()
        for name in names:assert (extraction/name).resolve().is_relative_to(extraction)
        z.extractall(extraction)
    project=extraction/'SUMO_KARS';log=out/'unpacked_smoke.txt'
    with log.open('w',encoding='utf-8') as stream:
        proc=subprocess.run([str(python),'tools/reproduce.py','--smoke'],cwd=project,stdout=stream,stderr=subprocess.STDOUT,timeout=180)
    probe="from tools.campaigns.benchmark import specs; x=specs('portable_probe',1,['static_80']); assert len(x)==4 and all('initial_scene' in r['overrides']['ngsim_scene_dir'] for r in x); print(len(x))"
    with (out/'unpacked_scene_probe.txt').open('w',encoding='utf-8') as stream:
        portable=subprocess.run([str(python),'-c',probe],cwd=project,stdout=stream,stderr=subprocess.STDOUT,timeout=60)
    verification={'archive':str(archive),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'entry_count':len(names),
        'commit':revision,'seed':1211,'unpack_root':str(project),'smoke_command':[str(python),'tools/reproduce.py','--smoke'],
        'smoke_exit':proc.returncode,'portable_scene_probe_exit':portable.returncode,
        'status':'DONE' if proc.returncode==0 and portable.returncode==0 else 'FAILED'}
    evidence=project/'docs/reproduction_20261103/stage7/smoke.json'
    if evidence.exists():verification['smoke']=json.loads(evidence.read_text())
    save(out/'package_verification.json',verification);record('stage7/team-package',verification['status'],
        'python tools/campaigns/package_for_team.py',str(out/'package_verification.json'))
    print(json.dumps({k:v for k,v in verification.items() if k!='smoke'},indent=2));return proc.returncode or portable.returncode

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--python',type=Path,default=Path(sys.executable));sys.exit(package(p.parse_args().python.resolve()))
