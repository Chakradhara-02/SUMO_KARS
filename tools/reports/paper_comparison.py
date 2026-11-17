"""Published versus fresh measured evidence. Command: python tools/reports/paper_comparison.py reference5."""
import argparse,json,sys
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit
from tools.reports.aggregate import mean_ci
from tools.reports.axis_metrics import road_axis_metrics


def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))


def event_window(folder):
    path=folder/'trace.jsonl'
    if not path.exists():return None
    rows=[]
    for line in path.open(encoding='utf-8'):
        try:r=json.loads(line)
        except json.JSONDecodeError:break
        if r['time']>6+1e-8:break
        rows.append(r['ego'])
    if len(rows)!=60 or abs(rows[-1]['timestamp']-6)>1e-8:return None
    return {'average_speed':float(np.mean([r['speed'] for r in rows])),
            **road_axis_metrics([r['speed'] for r in rows],[r['heading'] for r in rows],[r['timestamp'] for r in rows]),
            'x_at_3s':rows[29]['x'],'x_at_6s':rows[-1]['x'],'initial_x':rows[0]['x'],'initial_speed':rows[0]['speed']}


def fmt(value):
    if not value or value.get('mean') is None:return 'unavailable'
    if value.get('ci95') is None:return f"{value['mean']:.6g}; n={value['n_valid']}; CI unavailable"
    lo,hi=value['ci95'];return f"{value['mean']:.6g} [{lo:.6g}, {hi:.6g}]; n={value['n_valid']}"


def inside(value,estimate):return estimate and estimate.get('ci95') and estimate['ci95'][0]<=value<=estimate['ci95'][1]


def main(campaign):
    out=ROOT/'docs/reproduction_20261103/stage6';published=read(out/'published_tables.json');agg=read(ROOT/'results/aggregate'/f'{campaign}.json')
    index={(r['condition'].split('_from_')[0],r['method']):r for r in agg['tables']};prefix={};prefix_trials=[]
    for source in (campaign,'signal_windows','lead_diagnostic_next','stage2c'):
        for checkpoint in (ROOT/'results/raw'/source).rglob('checkpoint.json'):
            row=read(checkpoint);s=row['spec'];condition=s['condition'].split('_from_')[0];method=s['method']
            if source=='stage2c':
                if not condition.startswith('lead_'):continue
                condition='lead_braking_'+condition.split('_')[-1];method='KARS' if method=='intent' else 'RS'
            if not condition.startswith(('red_to_green','green_to_red','lead_braking')):continue
            m=event_window(checkpoint.parent)
            if m:prefix.setdefault((condition,method,source),[]).append(m)
            prefix_trials.append({'condition':condition,'method':method,'seed':s['seed'],'source_campaign':source,
                'source_commit':row['commit'],'trial_status':row['status'],'event_window':m})
    def samples(condition,method):
        for source in (campaign,'signal_windows','lead_diagnostic_next','stage2c'):
            found=prefix.get((condition,method,source),[])
            if found:return found,source
        return [],'unavailable'
    save(out/'event_windows.json',{'commit':commit(),'command':sys.argv,'window_seconds':6,'complete_prefix_only':True,'trials':prefix_trials})
    text='# Stage 6: published versus measured\n\nPublished values were visually transcribed from the supplied IEEE PDF, DOI 10.1109/JIOT.2025.3613790, Tables I–IV. Local values are from this run only. CIs are Wilson for rates and percentile bootstrap for available trial means. The original raw trials and author configurations are unavailable; this is not a statistical replication of the paper.\n\n'
    text+='Wall-censored trials and simulator errors are excluded from scientific rate denominators. Missing full-route outcomes stay unavailable. Dynamic tables use separate six-second diagnostic windows. Road-axis acceleration is the finite difference of measured forward speed projected by heading. Jerk uses the acceleration interval midpoints. Author windows and stencils are unavailable. Single-trial mean confidence intervals are unavailable; one route does not estimate population uncertainty.\n\n## Table I: construction\n\n| Published condition / method | Published pass / speed | Local condition / method | Strict success (Wilson 95% CI) | Measured speed (bootstrap CI), m/s | Assessment |\n|---|---|---|---|---|---|\n'
    table=[]
    for p in published['table_I']:
        methods={'KARS':'KARS','A*':'ASTAR','Frenetix':'FRENET'};method=methods[p['method']]
        sizes=(p['size'],) if p['size']!='large' else ('large_10x4p5','large_12x3')
        for size in sizes:
            for source in ('synthetic','ngsim'):
                condition=f'construction_{source}_{size}';r=index.get((condition,method),{});rate=r.get('strict_success',{});speed=r.get('average_speed')
                ci=rate.get('ci95');actual=f"{rate['k']}/{rate['n']} [{ci[0]:.4f}, {ci[1]:.4f}]" if ci else 'unavailable'
                agreement=bool(inside(p['passes']/p['n'],rate) and inside(p['average_speed'],speed) and rate.get('k',0)>0)
                label='partially reproduced' if agreement else 'contradicted'
                why='source scenes and baseline versions differ' if agreement else 'arrival/speed agreement not verified'
                if not rate.get('n',0):label,why='unverified','no observed full-route outcome'
                elif rate['n']<5:label,why='unverified','fewer than five observed routes; reconstructed scene'
                if p['method']=='Frenetix':why+='; local sampler is not Frenetix'
                if p['size']=='large':why+='; printed size is ambiguous'
                text+=f"| {p['size']} / {p['method']} | {p['passes']}/{p['n']} / {p['average_speed']:.4f} | {condition} / {method} | {actual} | {fmt(speed)} | {label}: {why} |\n"
                table.append({'published':p,'condition':condition,'method':method,'measured':r,'assessment':label,'reason':why})
    dynamic=[]
    for name in ('table_II','table_III','table_IV'):
        item=published[name];text+=f"\n## {name.replace('_',' ')}: {item['kind']}\n\n| Onset (s) / method | Published ax RMS / max jerk | Measured prefix ax RMS [CI] | Measured prefix max jerk [CI] | Assessment |\n|---|---:|---|---|---|\n"
        for p in item['rows']:
            for method in ('KARS','RS'):
                condition=f"{item['kind']}_{p['delay']}";values,source=samples(condition,method)
                ax=mean_ci([r['acceleration_rms'] for r in values]);jerk=mean_ci([r['max_jerk'] for r in values]);a,j=p[method]
                agreement=bool(inside(a,ax) and inside(j,jerk))
                label='partially reproduced' if agreement else 'contradicted' if len(values)>1 else 'unverified'
                why='point values within CI; reconstructed scene/window' if agreement else 'published point outside measured CI' if values else 'no complete prefix'
                if len(values)<2:
                    label='unverified'
                    why='one fixed-scene diagnostic prefix; population uncertainty unavailable' if values else 'no complete prefix'
                if source=='stage2c':why+='; fixed-seed intent ablation'
                if source=='signal_windows':why+='; diagnostic prefix only'
                text+=f"| {p['delay']} / {method} | {a:.4f} / {j:.4f} | {fmt(ax)} | {fmt(jerk)} | {label}: {why} |\n"
                dynamic.append({'table':name,'condition':condition,'method':method,'published':[a,j],'ax_rms':ax,'max_jerk':jerk,'source':source,'assessment':label,'reason':why})
    c=read(ROOT/'docs/reproduction_20261103/stage2c/summary.json');a=c['actuation']['aligned'];static=c['static']
    text+='\n## Figure behavior\n\n| Figure | Published behavior | Fresh measured comparison | Assessment |\n|---|---|---|---|\n'
    areas=read(out/'static_area.json')['rows'];area_values=', '.join(f"{r['terminal_area_m2']:.6g}" for r in areas)
    text+=f"| 7 | Reachable area orders 80 > 60 > 30 | Local terminal-layer area (80/60/30): {area_values} m². The two high caps do not cut this reachable velocity envelope | partially reproduced |\n"
    text+=f"| 8 | Distinct speed profiles across caps | 80/60 maximum difference {static['80_60_max_delta_mps']}; 80/30 {static['80_30_max_delta_mps']:.6g} m/s in this reconstructed fixture | contradicted |\n"
    checkpoint=out.parent/'stage5/construction_representative.json'
    if checkpoint.exists():
        route=read(checkpoint)
        outcome=(f"Seed {route['spec']['seed']} representative ends x={route['last_sample']['x']:.6g} m "
                 f"after {route['simulated_seconds']} s, with {route['inbound_lane_transitions']} inbound lane transition "
                 f"and arrival={route['arrived']}. The single route is separate from Table I")
        construction_assessment='contradicted' if route['termination']=='duration_limit' and not route['arrived'] else 'unverified'
    else:
        outcome=f"Aligned actuator ends x={a['final']['x']:.6g} m at speed={a['final']['speed']:.6g} m/s before the first area"
        construction_assessment='contradicted'
    text+=f"| 10 | Ego passes both construction areas with lane changes | {outcome} | {construction_assessment} |\n"
    for figure,kind,delays,claim in [(13,'red_to_green',(1,3,6),'Smoother anticipation of red-to-green'),(14,'green_to_red',(1,3,4),'Smoother anticipation of green-to-red')]:
        cases=[]
        for d in delays:
            ka,_=samples(f'{kind}_{d}','KARS');rs,_=samples(f'{kind}_{d}','RS')
            if ka and rs:cases.append(float(np.mean([v['max_jerk'] for v in ka]))<float(np.mean([v['max_jerk'] for v in rs])))
        label='partially reproduced' if any(cases) else 'contradicted' if cases else 'unverified';extra=''
        if figure==14:
            network=ET.parse(ROOT/'sumo/network/road.net.xml');entry=float(network.find(".//edge[@id='in']/lane").get('shape').split()[-1].split(',')[0])
            vals,_=samples('green_to_red_3','KARS')
            if vals:extra=f"; at 3 s KARS x={vals[0]['x_at_3s']:.6g} m vs entrance x={entry:.6g} m (paper's advance crossing not reproduced)" if vals[0]['x_at_3s']<entry else '; crossing entrance alone is not clearing the junction'
        text+=f'| {figure} | {claim} | Lower KARS mean prefix jerk in {sum(cases)}/{len(cases)} available timing comparisons{extra} | {label} |\n'
    binding=sum(int(x['arms']['intent']['binding_horizons']) for x in c['intent']);delta=max(x['max_speed_delta'] for x in c['intent'])
    text+=f'| 15 | Advance lane change for lead braking | Stage 2c intent ablation: {binding} binding chosen horizons, no demonstrated advance avoidance in this fixture | contradicted |\n'
    text+=f'| 16 | Smoother ego speed under anticipation | Stage 2c fixed-scene paired maximum ego speed delta {delta:.6g} m/s; see Table IV for trial prefixes | contradicted |\n'
    text+='\nNo objective or scenario parameter was changed to improve agreement after observing the comparison. See the ledger and per-trial checkpoints for failures, commands, seeds and source identities.\n'
    save(out/'comparison.json',{'commit':commit(),'command':sys.argv,'campaign':campaign,'table_I':table,'dynamic':dynamic})
    (out/'COMPARISON.md').write_text(text,encoding='utf-8');record('stage6/comparison','DONE',f'python tools/reports/paper_comparison.py {campaign}',str(out/'COMPARISON.md'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('campaign');main(parser.parse_args().campaign)
