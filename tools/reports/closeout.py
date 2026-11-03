"""Report fresh Stage 2c evidence. Command: python tools/reports/closeout.py."""
import json,sys,math
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from tools.campaigns.common import save,record,commit
from kars.research.knowledge import ResearchKnowledge
from kars.research.dynamics import PointState
from kars.research.intent import braking_pose


def load(path):return json.loads(Path(path).read_text())


def margin(plan,lead,onset,broadcast):
    tr=plan['trajectory'];values=[]
    for k,t in enumerate(tr['time'][:-1]):
        end=tr['time'][k+1];breaks=sorted({t,end,*[x for x in (onset,onset+2,onset+lead.vx/2) if t<x<end]})
        for left,right in zip(breaks,breaks[1:]):
            dt=left-t;ego_x=tr['x'][k]+tr['velocity'][k]*dt+.5*tr['acceleration'][k]*dt*dt
            if broadcast:x,_,v,_,a,_=braking_pose(lead,left,onset,2,2)
            else:x,v,a=lead.x+lead.vx*(left-lead.time),lead.vx,0.
            p=x-ego_x;v-=tr['velocity'][k]+tr['acceleration'][k]*dt;a-=tr['acceleration'][k];h=right-left
            ts=[0.,h]
            if abs(a)>1e-12 and 0<-v/a<h:ts.append(-v/a)
            values.extend(p+v*s+.5*a*s*s for s in ts)
    return min(values)


def main():
    out=ROOT/'docs/reproduction_20261103/stage2c';raw=ROOT/'results/raw/stage2c';summary={'commit':commit(),'command':sys.argv,'seed':1211}
    selection=load(out/'solver_selection.json');summary['solver']=selection;summary['actuation']={};summary['intent']=[]
    for mode in ('default','aligned'):
        folder=raw/'construction'/mode/'1211';act=load(folder/'actuation.json');errors=[a['remaining_offset'] for a in act if 'remaining_offset' in a]
        ego=pd.read_csv(folder/'ego.csv');summary['actuation'][mode]={'tracking_rms_m':float(np.sqrt(np.mean(np.array(errors)**2))),
            'tracking_max_m':max(map(abs,errors)),'reported_limits':act[0]['before'],'sublane_resolution_m':.2,
            'final':ego.iloc[-1][['x','y','speed']].to_dict(),'metrics':load(folder/'metrics.json')}
    for onset in (1,2,3,4):
        arms={};detailed={}
        for mode in ('no_intent','intent'):
            folder=raw/f'lead_{onset}'/mode/'1211';plans=load(folder/'plans.json');traffic=pd.read_csv(folder/'traffic.csv');ego=pd.read_csv(folder/'ego.csv')
            lead_rows=traffic[traffic.vehicle_id=='lead'];rows=[]
            for p in plans:
                if not p['trajectory']:continue
                observed=lead_rows.iloc[int(np.argmin(abs(lead_rows.timestamp-p['time'])))];lead=PointState(observed.x,observed.speed,observed.y,0,observed.timestamp)
                kg=ResearchKnowledge()
                if mode=='intent':kg.publish_braking_intent('lead',onset,2,duration=2,published=p['time'])
                kg.add_vehicle('lead',lead,observed.length,observed.width,60,.1)
                constraints=[{**r.__dict__,'region':r.region.wkt} for r in kg.restrictions()]
                clearance=float(margin(p,lead,onset,mode=='intent')-observed.length)
                rows.append({'time':p['time'],'onset':onset,'lead_distance_front_to_front':float(observed.x-p['ego']['x']),
                    'minimum_continuous_longitudinal_clearance_m':clearance,'binding_at_1e_6m':clearance<=1e-6,
                    'restrictions':constraints,'chosen_plan':p['trajectory']})
            detailed[mode]=rows;arms[mode]={'speed':ego.speed.tolist(),'binding_horizons':sum(r['binding_at_1e_6m'] for r in rows),
                'minimum_clearance':min(r['minimum_continuous_longitudinal_clearance_m'] for r in rows),'replans':len(rows)}
        path=out/'intent'/f'lead_{onset}.json';save(path,{'onset':onset,'arms':detailed})
        summary['intent'].append({'onset':onset,'max_speed_delta':float(np.max(abs(np.array(arms['intent']['speed'])-arms['no_intent']['speed']))),
            'arms':{k:{a:b for a,b in v.items() if a!='speed'} for k,v in arms.items()},'details':str(path.relative_to(ROOT))})
    speeds={v:pd.read_csv(raw/f'static_{v}/KARS/1211/ego.csv').speed for v in (80,60,30)}
    summary['static']={'80_60_max_delta_mps':float(np.max(abs(speeds[80]-speeds[60]))),'80_30_max_delta_mps':float(np.max(abs(speeds[80]-speeds[30])))}
    save(out/'summary.json',summary)
    text='# Stage 2c measured closeout\n\nAll measurements below were run in this session; seed 1211. Commit and commands are in summary.json, solver/command.json, native trial inputs and the ledger. No exact reproduction claim.\n\n'
    text+=f"Primary solver: direct OSQP. Fresh full-fixture rejection counts: {selection['measured_rejections']}; {selection['fixture_solver_combinations']} combinations. Criterion was registered before execution. The paper names SQP; choosing a certified convex-QP solver is a documented implementation deviation, not recovery of the authors' solver. Other solvers remain selectable. The default-switch test failed before the change. Numerical differences from changing the default are intentional; no objective or bound changed.\n\n"
    text+='## Actuation\n\n| Mode | RMS tracking error (m) | Maximum error (m) | maxSpeedLat | lcAccelLat | Alignment |\n|---|---:|---:|---:|---:|---|\n'
    for mode,r in summary['actuation'].items():
        a=r['reported_limits'];text+=f"| {mode} | {r['tracking_rms_m']:.9f} | {r['tracking_max_m']:.9f} | {a['max_speed_lat']} | {a['lcAccelLat']} | {a['lateral_alignment']} |\n"
    text+='\nThe switch `paper_consistent_actuation: true` clones the ego type only, aligns lateral speed and acceleration magnitudes with planner bounds, and uses center alignment. Sublane resolution stays 0.2 m. Speed mode 31/lane-change mode 512 and collision protections remain enabled. Background types are unchanged. This is a reconstruction choice, not a recovered paper controller. Errors are target y minus next-step observed y over all response samples. Lower tracking error would not by itself establish reproduced lane changes. Full native outcomes are in summary.json.\n\n'
    text+='## Braking intent binding\n\nBinding criterion: minimum lead-rear minus ego-front clearance <=1e-6 m. Minimum is checked analytically over relative quadratic motion, splitting at onset/release/stop and each trajectory interval. Positive longitudinal clearance alone excludes collision regardless of lateral offset. Every queried restriction (including acceleration), distance, onset and before/after chosen trajectory is saved under intent/.\n\n| Onset | No-intent binding horizons | Intent binding horizons | Intent minimum clearance (m) | Max ego speed delta (m/s) |\n|---|---:|---:|---:|---:|\n'
    for r in summary['intent']:text+=f"| {r['onset']} | {r['arms']['no_intent']['binding_horizons']} | {r['arms']['intent']['binding_horizons']} | {r['arms']['intent']['minimum_clearance']:.9f} | {r['max_speed_delta']:.9f} |\n"
    text+='\nThe original 35 m front-to-front gap, six-second horizon and chosen decelerating trajectory leave the lead restrictions nonbinding when the table reports positive clearance. No gap, timing, weight or horizon was changed to force an advantage. Absence of a measured benefit remains a failure to reproduce advance avoidance, even though message extraction is operational.\n\n'
    text+=f"Static profiles: fresh 80/60 maximum speed difference {summary['static']['80_60_max_delta_mps']} m/s; 80/30 difference {summary['static']['80_30_max_delta_mps']} m/s. Preserve the 80/60 result as inconsistent with the requested Fig.8 distinction. No objective/constants were changed to manufacture separation.\n\nFull Python/JavaScript test logs and XML are adjacent. Stage 3 follows only after this checkpoint.\n"
    (out/'STAGE2C.md').write_text(text,encoding='utf-8');record('stage2c/report','DONE','python tools/reports/closeout.py',str(out/'STAGE2C.md'))


if __name__=='__main__':main()
