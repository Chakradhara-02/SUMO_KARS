"""Build committed team ZIP and exercise fresh extraction. Command: python tools/campaigns/package_for_team.py."""
import argparse,hashlib,io,json,os,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit,hashes


def package(python):
    out=ROOT/'docs/reproduction_20261103/stage7';out.mkdir(parents=True,exist_ok=True);revision=commit()
    archive=out/'SUMO_KARS_Team_Project.zip'
    packed=subprocess.check_output(['git','archive','--format=zip','--prefix=SUMO_KARS/',revision],cwd=ROOT)
    omitted=[]
    with zipfile.ZipFile(io.BytesIO(packed)) as source,zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            if '/docs/references/' in item.filename and item.filename.lower().endswith('.pdf'):
                omitted.append(item.filename);continue
            target.writestr(item,source.read(item))
        target.writestr('SUMO_KARS/BUILD_COMMIT.txt',revision+'\n')
    scratch=out/'.package_check';scratch.mkdir(exist_ok=True);index=0
    while (scratch/f'p{index}').exists():index+=1
    extraction=(scratch/f'p{index}').resolve();extraction.mkdir()
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        names=z.namelist()
        for name in names:assert (extraction/name).resolve().is_relative_to(extraction)
        z.extractall('\\\\?\\'+str(extraction) if os.name=='nt' else extraction)
    project=extraction/'SUMO_KARS';log=out/'unpacked_smoke.txt'
    workspace_hashes = hashes()
    byte_mismatches = []
    normalized_mismatches = []
    for name in workspace_hashes:
        working = (ROOT / name).read_bytes()
        archived = (project / name).read_bytes()
        if working != archived:
            byte_mismatches.append(name)
        if working.replace(b'\r\n', b'\n') != archived.replace(b'\r\n', b'\n'):
            normalized_mismatches.append(name)
    with log.open('w',encoding='utf-8') as stream:
        proc=subprocess.run([str(python),'tools/reproduce.py','--smoke'],cwd=project,stdout=stream,stderr=subprocess.STDOUT,timeout=180)
    probe="from tools.campaigns.benchmark import specs; x=specs('portable_probe',1,['static_80']); assert len(x)==4 and all('initial_scene' in r['overrides']['ngsim_scene_dir'] for r in x); print(len(x))"
    with (out/'unpacked_scene_probe.txt').open('w',encoding='utf-8') as stream:
        portable=subprocess.run([str(python),'-c',probe],cwd=project,stdout=stream,stderr=subprocess.STDOUT,timeout=60)
    verification={'archive':str(archive),'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'entry_count':len(names),
        'commit':revision,'seed':1211,'unpack_root':str(project),'omitted_reference_pdfs':omitted,'smoke_command':[str(python),'tools/reproduce.py','--smoke'],
        'smoke_exit':proc.returncode,'portable_scene_probe_exit':portable.returncode,
        'workspace_source_sha256':workspace_hashes,'core_byte_mismatches':byte_mismatches,
        'core_source_mismatches_excluding_crlf':normalized_mismatches,
        'status':'DONE' if proc.returncode==0 and portable.returncode==0 and not normalized_mismatches else 'FAILED'}
    evidence=project/'docs/reproduction_20261103/stage7/smoke.json'
    if evidence.exists():verification['smoke']=json.loads(evidence.read_text())
    save(out/'package_verification.json',verification);record('stage7/team-package',verification['status'],
        'python tools/campaigns/package_for_team.py',str(out/'package_verification.json'))
    print(json.dumps({k:v for k,v in verification.items() if k!='smoke'},indent=2));return proc.returncode or portable.returncode or int(bool(normalized_mismatches))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--python',type=Path,default=Path(sys.executable));sys.exit(package(p.parse_args().python.resolve()))
