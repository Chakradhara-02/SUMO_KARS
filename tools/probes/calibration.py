"""Pre-registered plan-only calibration/evaluation. Command: python tools/probes/calibration.py."""
import itertools,json,sys,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit,tests,hashes
from tools.probes.scenes import fixture
from tools.probes.research_sensitivity import parameter_inventory


def measure(config,seed,center,dimensions=(6.,6.)):
    planner,state,kg,allowed,line,ego,scene=fixture('stage3',config,seed,center,dimensions)
    started=time.perf_counter();p=planner.plan(state,kg,allowed,line,ego['length_m'],ego['width_m'])
    return {'seed':seed,'center':center,'dimensions':dimensions,'config':config,'feasible':p.feasible,'reason':p.reason,
        'ax_rms':float(np.sqrt(np.mean(p.trajectory.controls[:,0]**2))) if p.feasible else None,
        'terminal':p.trajectory.states[-1].vector().tolist() if p.feasible else None,
        'wall_seconds':time.perf_counter()-started,'timings_ms':p.timings_ms,'source_scene_sha256':scene['source_sha256']}


def main():
    out=ROOT/'docs/reproduction_20261103/stage3';inventory=parameter_inventory()
    inventory['additional_choices']={'actuation_alignment':'switchable ego maxSpeedLat/lcAccelLat equal model bounds; SUMO safety unchanged',
        'sublane_resolution':'.2 m default retained','braking_protocol':'reconstructed onset/deceleration/duration KG message',
        'RS_view':'current signal held, no schedules or intent','inflation':'front-bumper x upper +length, lateral +/- width/2, zero extra uncertainty',
        'both_beta_readings':'three_weights: beta1 accel + beta2 jerk + beta3 reference; printed_beta2 uses beta2 for reference'}
    save(out/'inventory.json',inventory)
    text='# Parameter inventory\n\nGenerated from the current code/configuration in this run. Paper source claims are provisional until the Stage 6 PDF cross-check. Author values are not recovered.\n\n| Parameter | Current value | Source classification | Note |\n|---|---|---|---|\n'
    for r in inventory['config_parameters']:text+=f"| {r['parameter']} | `{r['current_value']}` | {'paper' if r['status']=='SPECIFIED' else 'reconstruction/default'} | {r['note']} |\n"
    text+='\n## Ambiguities and fixed choices\n\n'+json.dumps({k:v for k,v in inventory.items() if k!='config_parameters'},indent=2)
    (out/'PARAMETERS.md').write_text(text,encoding='utf-8')
    candidates=[dict(alpha=a,beta=b,merge_threshold=m,trajectory_objective_reading=r) for a,b,m,r in itertools.product(
        ([1.,1.,1.],[2.,1.,1.],[1.,2.,1.],[1.,1.,2.]),([.1,.3,1.],[.2,.3,1.],[.1,.6,1.],[.1,.3,2.]),(0.,.25,1.),('three_weights','printed_beta2'))]
    save(out/'protocol.json',{'commit':commit(),'command':sys.argv,'source_sha256':hashes(),'candidates':candidates,
        'calibration':[[9101,132],[9102,136]],'evaluation':[[9201,130],[9202,138]],
        'selection':'highest finite-horizon feasibility fraction, lowest mean planned ax RMS, lexicographic config; no published values'})
    rows=[]
    for i,c in enumerate(candidates):
        path=out/'checkpoints'/f'{i}.json'
        if path.exists():row=json.loads(path.read_text())
        else:
            results=[measure(c,s,x) for s,x in ((9101,132.),(9102,136.))]
            row={'candidate':i,'config':c,'results':results,'feasible_count':sum(r['feasible'] for r in results),
                 'mean_ax_rms':float(np.mean([r['ax_rms'] for r in results if r['ax_rms'] is not None])) if any(r['feasible'] for r in results) else None}
            save(path,row)
        rows.append(row)
        print(i,row['feasible_count'],flush=True)
    best=min(rows,key=lambda r:(-r['feasible_count'],r['mean_ax_rms'] if r['mean_ax_rms'] is not None else float('inf'),json.dumps(r['config'],sort_keys=True)))
    save(out/'selection.json',{'commit':commit(),'selected':best,'scope':'tuned finite-horizon construction plans; not arrival calibration'})
    record('stage3/selection','DONE','python tools/probes/calibration.py',str(out/'selection.json'))
    evaluations=[{'setting':name,**measure(c,s,x)} for name,c in [('untuned_default',{}),('calibrated',best['config'])] for s,x in ((9201,130.),(9202,138.))]
    geometry=[measure({},9201,130.,d) for d in ((6.,3.),(8.,4.5),(10.,4.5),(12.,3.))]
    save(out/'results.json',{'commit':commit(),'command':sys.argv,'calibration':rows,'evaluation':evaluations,'geometry_readings':geometry})
    record('stage3/evaluation','DONE','python tools/probes/calibration.py',str(out/'results.json'));tests('stage3')


if __name__=='__main__':main()
