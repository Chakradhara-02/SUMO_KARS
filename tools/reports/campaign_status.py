"""Archive Stage 5 attempt counts and diagnostic profiles. Command: python tools/reports/campaign_status.py."""
import json,sys,collections
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit


def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))


def main():
    out=ROOT/'docs/reproduction_20261103/stage5';raw=ROOT/'results/raw';status=read(out/'runtime_blocker.json')
    rows=[read(p) for p in (raw/'reference5').rglob('checkpoint.json')];failures=collections.Counter(r.get('error','none') for r in rows)
    signal=read(out/'signal_window_results.json');counts=collections.Counter(r['status'] for r in signal['runs'])
    result={'commit':commit(),'command':sys.argv,'full_route':status,'failure_reasons':dict(failures),
        'signal_statuses':dict(counts),'signal_wall_seconds':signal['wall_seconds'],'source_checkpoint_count':len(rows)}
    save(out/'summary.json',result);save(out/'reference5_checkpoints.json',rows)
    text='# Stage 5: campaigns and runtime blocker\n\nThe registered five-trial first pass did not finish. Do not claim five or fifteen measurements per cell.\n\n'
    text+=f"| Metric | Observed |\n|---|---:|\n| Full-route slots planned | {status['planned']} |\n| Terminal failure checkpoints | {len(rows)} |\n| Completed full routes | {sum(r['status']=='DONE' for r in rows)} |\n| Pending, including interrupted slots | {status['pending_including_interrupted']} |\n| Elapsed to last checkpoint (s) | {status['elapsed_at_last_checkpoint_seconds']:.6g} |\n| Linear projection at measured attempt throughput (min) | {status['linear_projection_minutes']:.6g} |\n"
    text+=f"\nFailure reasons: `{dict(failures)}`. Each terminal failure is retained; pending slots never enter a denominator. There is no measured completed-run mean for unavailable cells. The duplicate-actor startup error is a separate adapter defect; its pre-fix failures remain part of this frozen attempt.\n\n"
    text+=f"Diagnostic signal windows: `{dict(counts)}`, wall time **{signal['wall_seconds']:.6g} s**. These are separately registered, matched short windows, not completed-route trials. They supplement the figure comparison; they do not fill missing campaign slots or inflate denominators. Braking/static/construction closeout data likewise remain diagnostic.\n\n"
    text+='The original source/configuration is recorded in reference5_protocol.json and each checkpoint. A resume at that exact source skips terminal checkpoints. A corrected or optimized source uses a new campaign ID. The publication comparison uses separate prefixes and per-method metadata. No relaxed rule, replay or post-hoc parameter selection was used.\n'
    (out/'STAGE5.md').write_text(text,encoding='utf-8')
    fig,axes=plt.subplots(3,3,figsize=(14,10),layout='constrained');c=raw/'stage2c'
    for speed in (80,60,30):
        e=pd.read_csv(c/f'static_{speed}/KARS/1211/ego.csv');axes[0,0].plot(e.timestamp,e.speed,label=f'{speed} km/h')
    axes[0,0].set(title='Static speed caps',ylabel='Ego speed (m/s)',xlabel='Time (s)');axes[0,0].legend(fontsize=8)
    for mode in ('default','aligned'):
        e=pd.read_csv(c/'construction'/mode/'1211/ego.csv');axes[0,1].plot(e.x,e.y,label=mode)
    axes[0,1].axvline(127,color='red',alpha=.4,label='First obstacle front');axes[0,1].set(title='Construction actuator comparison',xlabel='x (m)',ylabel='y (m)');axes[0,1].legend(fontsize=8)
    for mode in ('no_intent','intent'):
        e=pd.read_csv(c/'lead_1'/mode/'1211/ego.csv');axes[0,2].plot(e.timestamp,e.speed,label=mode)
    axes[0,2].axvline(1,color='gray',alpha=.5);axes[0,2].set(title='Lead intent ablation',xlabel='Time (s)',ylabel='Ego speed (m/s)');axes[0,2].legend(fontsize=8)
    for r,(kind,delays) in enumerate((('red_to_green',(1,3,6)),('green_to_red',(1,3,4))),1):
        for ax,delay in zip(axes[r],delays):
            for method in ('KARS','RS'):
                p=raw/'signal_windows'/f'{kind}_{delay}'/method/'10000'/'ego.csv'
                if p.exists():
                    e=pd.read_csv(p);ax.plot(e.timestamp,e.speed,label=method)
            ax.axvline(delay,color='gray',alpha=.5);ax.set(title=f'{kind.replace("_"," ")}: {delay} s',xlabel='Time (s)',ylabel='Ego speed (m/s)')
            if ax.get_legend_handles_labels()[0]:ax.legend(fontsize=8)
            else:ax.text(.5,.5,'No complete window',ha='center',transform=ax.transAxes)
    fig.suptitle('Measured diagnostic windows; not completed-route trials');fig.savefig(ROOT/'results/figures/reconstruction_profiles.png',dpi=150);plt.close(fig)
    record('stage5/report','DONE','python tools/reports/campaign_status.py',str(out/'STAGE5.md'))

if __name__=='__main__':main()
