"""Stage 7 git-preserving organization. Command: python tools/campaigns/organize.py --plan / --apply."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit

GROUPS={
    'probes':('audit_formula_usage','benchmark_reachability','build_offline_reachability','check_research_native_equivalence',
              'profile_research','research_probes','research_sensitivity','stage1_probes','stage1_verify',
              'stage2b_graph_witness','stage2b_minimum','stage2b_probes','validate_reproduction','verify_local_envelope'),
    'reports':('report_research_followup','report_stage1','stage2_report','stage2b_report'),
    'campaigns':('build_frontend','ngsim_dataset','ngsim_sumo','package_for_team','research_experiments','stage2_parallel','stage2_run','stage2b_run')}


def tracked():return subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')[:-1]


def plan():
    names=tracked();mapping={};groups={}
    for name in names:
        path=PurePosixPath(name)
        if name.startswith('tools/legacy/'):mapping[name]=name.replace('tools/legacy/','tools/campaigns/legacy/',1)
        elif len(path.parts)==2 and path.parts[0]=='tools':
            target=next((g for g,stems in GROUPS.items() if path.stem in stems),None)
            if target:mapping[name]=f'tools/{target}/{path.name}'
        elif len(path.parts)==1 and name.startswith('KARS_') and path.suffix=='.md':mapping[name]='docs/reports/'+name
        if name.startswith('tools/') and path.suffix in ('.py','.mjs','.js'):
            groups.setdefault(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),[]).append(name)
    duplicates=[v for v in groups.values() if len(v)>1]
    return {'commit':commit(),'moves':mapping,'identical_script_groups':duplicates,'deletions':[],
            'policy':'no deletes unless explicitly enumerated; distinguish historical scripts with different behavior'}


def translate_parent(match,old,new):
    n=int(match.group(1));before=(ROOT/old).parents[n]
    legacy=ROOT/'tools/legacy'
    if before==legacy:before=ROOT/'tools/campaigns/legacy'
    for i,p in enumerate((ROOT/new).parents):
        if p==before:return f'Path(__file__).resolve().parents[{i}]'
    return match.group(0)


def rewrite(old,new,mapping,existing):
    path=ROOT/new
    if path.suffix not in ('.py','.mjs','.js','.md','.cmd','.ps1') or path.name=='LEDGER.md':return False
    try:text=path.read_text(encoding='utf-8')
    except UnicodeDecodeError:return False
    changed=text
    if old!=new and path.suffix=='.py':
        changed=re.sub(r'Path\(__file__\)\.resolve\(\)\.parents\[(\d+)\]',lambda m:translate_parent(m,old,new),changed)
        changed=re.sub(r'Path\(__file__\)\.resolve\(\)((?:\.parent)+)(?!s)',lambda m:
            translate_parent(re.match(r'(\d+)',str(m[1].count('.parent')-1)),old,new),changed)
    if path.suffix=='.md':
        def link(m):
            raw=m[1];target=raw.strip('<>')
            if re.match(r'(^[a-zA-Z][\w+.-]*:|^/|^#)',target):return m[0]
            file,sep,fragment=target.partition('#');original=os.path.normpath(str(Path(old).parent/file)).replace('\\','/')
            destination=mapping.get(original,original)
            if original not in existing and not (ROOT/destination).exists():return m[0]
            relative=os.path.relpath(ROOT/destination,(ROOT/new).parent).replace('\\','/')+sep+fragment
            return ']('+('<'+relative+'>' if ' ' in relative or raw.startswith('<') else relative)+')'
        changed=re.sub(r'\]\(([^)\n]+)\)',link,changed)
    if path.suffix in ('.js','.mjs') and old!=new:
        def relative(m):
            q,s=m.groups();original=os.path.normpath(str(Path(old).parent/s)).replace('\\','/')
            if original not in existing:return m[0]
            dest=os.path.relpath(ROOT/mapping.get(original,original),(ROOT/new).parent).replace('\\','/')
            return q+(dest if dest.startswith('.') else './'+dest)+q
        changed=re.sub(r'([\'"])(\.{1,2}/[^\'"\n]+)\1',relative,changed)
    for source,dest in sorted(mapping.items(),key=lambda item:-len(item[0])):
        if source.startswith('tools/'):
            changed=changed.replace(source,dest).replace(source.replace('/','\\'),dest.replace('/','\\'))
            if source.endswith('.py'):
                a=source[:-3].replace('/','.');b=dest[:-3].replace('/','.')
                changed=re.sub(r'(?<![\w.])'+re.escape(a)+r'(?![\w.])',b,changed)
        elif source.startswith('KARS_') and path.suffix in ('.py','.mjs','.js','.cmd','.ps1'):
            for quote in ('"',"'"):changed=changed.replace(quote+source+quote,quote+dest+quote)
    if changed==text:return False
    path.write_text(changed,encoding='utf-8');return True


def main(apply):
    out=ROOT/'docs/reproduction_20261103/stage7';p=plan();save(out/'moves_plan.json',p)
    print('planned moves',len(p['moves']),'identical groups',p['identical_script_groups'],flush=True)
    if not apply:return
    existing=set(tracked());mapping=p['moves'];changed=[]
    for old,new in mapping.items():
        src,dst=(ROOT/old).resolve(),(ROOT/new).resolve()
        assert src.is_relative_to(ROOT) and dst.is_relative_to(ROOT) and src.is_file() and not dst.exists()
        dst.parent.mkdir(parents=True,exist_ok=True);subprocess.run(['git','mv','--',old,new],cwd=ROOT,check=True)
    for old in sorted(existing):
        new=mapping.get(old,old)
        if rewrite(old,new,mapping,existing):changed.append(new)
    save(out/'moves_applied.json',{**p,'rewritten_files':changed,'command':sys.argv})
    record('stage7/moves','DONE','python tools/campaigns/organize.py --apply',str(out/'moves_applied.json'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();m=parser.add_mutually_exclusive_group(required=True);m.add_argument('--plan',action='store_true');m.add_argument('--apply',action='store_true');main(parser.parse_args().apply)
