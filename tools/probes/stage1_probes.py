'Re-run independent Stage 1 probes and save measured, scoped evidence.\n\nCommand: python tools/probes/stage1_probes.py'
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
p.add_argument('--source-root',type=Path,default=ROOT);a=p.parse_args()
sys.path.insert(0,str(a.source_root.resolve()))
from tools.probes.validate_reproduction import validate
from tools.probes.research_probes import continuous_probe,semantic_probes
from kars.research.knowledge import ResearchKnowledge
from kars.research.dynamics import PointState,PointMassModel
from kars.research.planner import configuration_space
from kars.research.trajectory import segment_valid
from kars.research.reachability import OfflineReachability
from kars.research.adjustment import adjust_reachable_set
from shapely.geometry import box,Point


def run():
    result={'command':sys.argv,'seed':1211,'superposition_and_graph':validate(),
        'semantic_mutations':semantic_probes(),'continuous_counterexample':continuous_probe()}
    kg=ResearchKnowledge();kg.add_vehicle('other',PointState(0,10,0,0),4,1.8,1,.1)
    restrictions=[configuration_space(r,5,1.8) for r in kg.restrictions()]
    state=PointState(5.25,0,1.8001,-.02);t=.03
    ego=box(state.x-5,state.y+state.vy*t+.5*t*t-.9,state.x,state.y+state.vy*t+.5*t*t+.9)
    other=box(10*t-4,-.9,10*t,.9)
    result['moving_occupancy']={'validator_accepts':segment_valid(state,[0,1],.1,restrictions),
        'actual_overlap_m2':ego.intersection(other).area,'time_s':t,
        'scope':'isolated validator counterexample; not a full planner collision'}
    try:
        from kars.research.viability import refine_continuous_viability,ViabilityBudgetExceeded
    except ImportError:
        result['prepass']={'available':False}
    else:
        model=PointMassModel(.1);initial=PointState(100,7.263384,0,0)
        graph=adjust_reachable_set(OfflineReachability.build(model,30,1).project(initial,model.states),[],box(-100,-100,108.5,100)).graph
        q=initial
        for _ in range(2):q=model.step(q,[1.9,0])
        refined=refine_continuous_viability(graph,model)
        matching=[str(n) for n,d in refined.graph.nodes(data=True) if d['layer']==2
            and d['cell'].longitudinal.covers(Point(q.x,q.vx)) and d['cell'].lateral.covers(Point(q.y,q.vy))]
        result['prepass']={'original_cells':len(graph),'remaining_pieces':refined.pieces,
            'removed_cells':refined.removed_cells,'tightened_cells':refined.tightened_cells,
            'bad_state_matching_pieces':matching,'elapsed_ms':refined.elapsed_ms,'scope':refined.scope}
        started=time.perf_counter()
        try:
            exact=refine_continuous_viability(graph,model,mode='exact',max_seconds=1.)
            result['exact_prepass_budget_probe']={'completed':True,'removed_cells':exact.removed_cells,'remaining_pieces':exact.pieces}
        except ViabilityBudgetExceeded as error:
            result['exact_prepass_budget_probe']={'completed':False,'reason':str(error)}
        result['exact_prepass_budget_probe']['elapsed_ms']=(time.perf_counter()-started)*1000
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':run()
