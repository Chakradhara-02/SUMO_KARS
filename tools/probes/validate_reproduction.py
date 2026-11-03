'Independent numerical/checkpoint probes, not a paper-fidelity percentage.\n\nCommand: python tools/probes/validate_reproduction.py'
from pathlib import Path
import argparse,itertools,json,platform,os,sys,hashlib,tempfile,importlib.metadata,subprocess,shutil
import numpy as np
import networkx as nx
from shapely.geometry import box,LineString
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from kars.research.dynamics import PointMassModel,PointState
from kars.research.reachability import input_effect,OfflineReachability,OfflineDataUnavailable
from kars.research.knowledge import ResearchKnowledge,K
from kars.research.adjustment import adjust_reachable_set
from kars.research.corridors import DrivableArea,DrivingCorridor
from rdflib import Literal


def validate():
    model=PointMassModel(.2);initial=PointState(3,8,2,-.5)
    A=np.array([[1,.2,0,0],[0,1,0,0],[0,0,1,.2],[0,0,0,1]])
    B=np.array([[.02,0],[.2,0],[0,.02],[0,.2]])
    direct=[]
    for controls in itertools.product(list(itertools.product([-4,2],[-2,2])),repeat=2):
        z=initial.vector()
        for u in controls:z=A@z+B@u
        direct.append(z)
    projected=input_effect(model,2).project(model,initial,2)
    directions=np.random.default_rng(2026).normal(size=(40,4))
    error=max(abs(projected.support(d)-max(np.array(direct)@d)) for d in directions)
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'offline.json';offline=OfflineReachability.build(model,6,.5);offline.save(path)
        restored=OfflineReachability.load(path,model,6,.5)
        raw=restored.project(PointState(10,8,0,0),model.states)
        result=adjust_reachable_set(raw,[],box(0,-3,100,3));graph=result.graph
        terminal=[n for n in graph if graph.nodes[n]['layer']==6]
        backwards=set(terminal)
        for n in terminal:backwards.update(nx.ancestors(graph,n))
        dead=set(graph)-backwards
        try:OfflineReachability.load(Path(folder)/'not_present.json',model);missing=False
        except OfflineDataUnavailable:missing=True
    knowledge=ResearchKnowledge();knowledge.add_lane_slice('lane',box(0,-2,100,2),4)
    knowledge.add_speed_zone('zone',box(10,-3,50,3),12)
    before=knowledge.restrictions()[0].prohibited_velocity[0]
    knowledge.static.set((K.zone,K.hasSpeedLimitValue,Literal(6.)))
    after=knowledge.restrictions()[0].prohibited_velocity[0]
    area=[DrivingCorridor((DrivableArea(1,0,box(0,0,width,3),frozenset()),)).score for width in [2,20]]
    assert error<1e-9 and not dead and missing and (before,after)==(12,6) and area==[6,60]
    sources=[*sorted((ROOT/'kars/research').glob('*.py')),ROOT/'research_config.yaml',ROOT/'knowledge_graph/ontology/research.ttl']
    return {'superposition_reference_terminal_states':len(direct),'superposition_max_support_error':error,
        'offline_missing_data_fails':missing,'retained_graph_nodes':len(graph),'retained_graph_dead_ends':len(dead),
        'semantic_only_speed_cap_before_after':[before,after],'physical_corridor_areas_m2':area,
        'hardware':{'processor':platform.processor(),'logical_cpus':os.cpu_count(),'platform':platform.platform()},
        'python':platform.python_version(),'dependencies':{p:importlib.metadata.version(p) for p in ['numpy','scipy','shapely','pandas','rdflib','traci','sumolib','eclipse-sumo','pytest','PyYAML']},
        'sumo_binary':{'path':shutil.which('sumo'),'version':subprocess.check_output(['sumo','--version'],text=True).splitlines()[0]},
        'thread_environment':{p:os.environ.get(p) for p in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS']},
        'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        'exact_paper_reproduction':False,'scope':'Numerical and pipeline checks; no claim of original-data/baseline/parameter equivalence'}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'KARS_VALIDATION.json');args=p.parse_args()
    result=validate();args.output.write_text(json.dumps(result,indent=2,allow_nan=False));print(json.dumps(result,indent=2))
