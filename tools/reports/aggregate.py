"""Per-condition Wilson/bootstrap summaries. Command: python tools/reports/aggregate.py CAMPAIGN."""
import argparse,json,sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import binomtest
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit


def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;den=1+z*z/n
    middle=(p+z*z/(2*n))/den;radius=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [float(max(0,middle-radius)),float(min(1,middle+radius))]


def mean_ci(values):
    a=np.asarray([x for x in values if x is not None and np.isfinite(x)],dtype=float)
    if not len(a):return {'n_valid':0,'mean':None,'ci95':None}
    if len(a)==1:return {'n_valid':1,'mean':float(a[0]),'ci95':None}
    rng=np.random.default_rng(2701);means=rng.choice(a,(2000,len(a)),replace=True).mean(axis=1)
    return {'n_valid':len(a),'mean':float(a.mean()),'ci95':np.quantile(means,[.025,.975]).tolist()}


def is_censored(row):
    return (row['status']=='CENSORED' or row.get('termination')=='wall_timeout'
            or 'wall timeout' in (row.get('error') or ''))


def observed(row):
    return (bool(row.get('metrics')) and not is_censored(row) and row.get('termination') not in ('worker_error','simulator_failure')
            and row['status'] in ('DONE','FAILED'))


def summarize(rows):
    censored=[r for r in rows if is_censored(r)]
    active=[r for r in rows if observed(r)]
    n=len(active)
    blocked=sum(r['status']=='BLOCKED' for r in rows)
    simulator_errors=sum(r.get('termination')=='simulator_failure' for r in rows)
    result={'n_attempted':len(rows)-blocked,'n_observed':n,'n_completed':sum(r['status']=='DONE' for r in active),
        'n_failed':sum(r['status']=='FAILED' for r in active),'n_censored':len(censored),
        'n_worker_errors':len(rows)-blocked-len(censored)-n-simulator_errors,
        'n_simulator_errors':simulator_errors,'n_blocked':blocked}
    for name,key in [('strict_success','compliant_success'),('collision_free_arrival','collision_free_arrival')]:
        k=sum(int(r.get('metrics',{}).get(key,0)) for r in active);result[name]={'k':k,'n':n,'rate':k/n if n else None,'ci95':wilson(k,n)}
    for key in ['average_speed','acceleration_rms','max_jerk','minimum_clearance','controller_fallback_count','sumo_intervention_count','sumo_intervention_proxy_count']:
        result[key]=mean_ci([r.get('metrics',{}).get(key) for r in active])
    timings=[t for r in active for t in r.get('metrics',{}).get('planning_time_ms',[])]
    result['planning_ms']={'n_replans':len(timings),**{f'p{p}':float(np.percentile(timings,p)) if timings else None for p in (50,95,99)}}
    return result


def paired(groups):
    results=[]
    for condition, method in sorted(groups):
        if method=='KARS' or (condition,'KARS') not in groups:
            continue
        matched=[]
        kars={r['spec']['seed']:r['metrics'] for r in groups[condition,'KARS']
              if observed(r) and r['spec'].get('full_route')}
        for row in groups[condition,method]:
            seed=row['spec']['seed']
            if seed in kars and observed(row) and row['spec'].get('full_route'):
                matched.append((kars[seed],row['metrics']))
        row={'condition':condition,'comparison':f'KARS minus {method}','n_pairs':len(matched)}
        for key in ('compliant_success','collision_free_arrival'):
            kars_only=sum(bool(a[key]) and not b[key] for a,b in matched)
            other_only=sum(bool(b[key]) and not a[key] for a,b in matched)
            discordant=kars_only+other_only
            row[key]={'kars_only':kars_only,'other_only':other_only,
                      'exact_p':float(binomtest(kars_only,discordant,.5).pvalue) if discordant
                                else 1. if matched else None}
        for key in ('average_speed','acceleration_rms','max_jerk','minimum_clearance'):
            row[key]=mean_ci([a[key]-b[key] for a,b in matched if a.get(key) is not None and b.get(key) is not None])
        results.append(row)
    return results


def main(campaign):
    rows=[json.loads(p.read_text()) for p in (ROOT/'results/raw'/campaign).rglob('checkpoint.json')];groups={}
    for r in rows:
        s=r['spec'];groups.setdefault((s['condition'],s['method']),[]).append(r)
    protocol = ROOT/'docs/reproduction_20261103/stage5'/f'{campaign}_protocol.json'
    planned = {}
    if protocol.exists():
        for spec in json.loads(protocol.read_text())['specs']:
            key = spec['condition'], spec['method']
            planned[key] = planned.get(key, 0) + 1
            groups.setdefault(key, [])
    tables=[]
    for (condition,method), trials in sorted(groups.items()):
        summary = summarize(trials)
        tables.append({'campaign':campaign,'condition':condition,'method':method,
                       'coverage':'observed' if summary['n_observed'] else 'no scientific outcome' if summary['n_attempted'] else 'not run',
                       'n_pending':max(0,planned.get((condition,method),len(trials))-len(trials)),
                       **summary})
    out=ROOT/'results/aggregate'/campaign;save(out.with_suffix('.json'),{'commit':commit(),'command':sys.argv,'bootstrap_seed':2701,'bootstrap_resamples':2000,
        'wall_censored_and_worker_errors_excluded_from_rate_denominator':True,'tables':tables,'paired':paired(groups)})
    flat=[]
    for row in tables:
        recordrow={}
        for k,v in row.items():
            if not isinstance(v,dict):recordrow[k]=v
            else:
                for a,b in v.items():recordrow[k+'_'+a]=json.dumps(b) if isinstance(b,list) else b
        flat.append(recordrow)
    pd.DataFrame(flat).to_csv(out.with_suffix('.csv'),index=False)
    record('stage4/aggregation','DONE',f'python tools/reports/aggregate.py {campaign}',str(out.with_suffix('.json')))
    print('cells',len(tables),'attempted',len(rows))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('campaign');main(parser.parse_args().campaign)
