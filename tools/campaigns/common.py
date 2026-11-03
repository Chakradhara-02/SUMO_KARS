"""Shared ledger/provenance helpers. Command: imported by stage runners."""
import json,subprocess,sys,hashlib
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[2]

def commit():
    packaged=ROOT/'BUILD_COMMIT.txt'
    if packaged.is_file():return packaged.read_text(encoding='utf-8').strip()
    return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()

def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(value,indent=2,default=str),encoding='utf-8');temp.replace(path)

def record(stage,status,command,output):
    row=f'- {datetime.now(timezone.utc).isoformat()} | {stage} | {status} | {commit()} | {command} | {output}\n'
    with (ROOT/'docs/reproduction_20261103/LEDGER.md').open('a',encoding='utf-8') as stream:stream.write(row)

def run(stage,cmd,output,timeout=None):
    path=ROOT/output;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8') as stream:
        result=subprocess.run(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout)
    record(stage,'DONE' if result.returncode==0 else 'FAILED',subprocess.list2cmdline(cmd),output)
    return result.returncode

def tests(stage):
    folder=f'docs/reproduction_20261103/{stage}'
    a=run(stage+'/pytest',[sys.executable,'-m','pytest','-q',f'--junitxml={folder}/pytest.xml'],folder+'/pytest.txt')
    js=list(map(str,sorted((ROOT/'tests').glob('*.test.mjs'))))
    b=run(stage+'/javascript',['node','--test',*js],folder+'/javascript.txt')
    return a==b==0

def hashes():
    return {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [*sorted((ROOT/'kars/research').glob('*.py')),ROOT/'research_config.yaml']}
