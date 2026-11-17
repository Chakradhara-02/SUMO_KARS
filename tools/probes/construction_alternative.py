"""Offline counterfactual at the initial state, with all archived restrictions."""
import json
from pathlib import Path
import sys

from shapely.geometry import Point,LineString,box
from shapely import from_wkt

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from tools.probes.construction_stop import restrictions
from kars.research.sumo import model_for,settings
from kars.research.dynamics import PointState
from kars.research.reachability import OfflineReachability
from kars.research.adjustment import adjust_reachable_set
from kars.research.search import dynamic_programming,layer_regions
from kars.research.costs import CostWeights,subcorridor_cost
from kars.research.trajectory import segment_valid
from kars.research.safety import conservative_segment_valid
from tools.campaigns.common import save,record,commit,hashes


def main():
    folder=ROOT/"results/raw/runtime_representative/construction_ngsim_small/KARS/10000"
    original=json.loads((folder/"plans.json").read_text())[0]
    config=settings(json.loads((folder/"inputs.json").read_text())["spec"]["overrides"])
    motion=original["continuous_motion"];time,*vector=motion["states"][0]
    state=PointState.from_vector(vector,time);model=model_for(config)
    offline=OfflineReachability.load(ROOT/"docs/reproduction_20261103/stage5/offline_30.json",model,30,1)
    allowed=box(original["ego"]["length"],-18+original["ego"]["width"]/2,1000,-original["ego"]["width"]/2)
    rules=restrictions(original);raw=offline.project(state,model.states)
    adjusted=adjust_reachable_set(raw,rules,allowed)
    history=[state];valid=True;conservative=True
    controls=[]
    for ax,_ in motion["controls"]:
        control=(ax,0.)
        valid &= segment_valid(state,control,.1,rules,allowed)
        conservative &= conservative_segment_valid(state,control,.1,rules,allowed)
        state=model.step(state,control);history.append(state);controls.append(control)
    nodes=[]
    for node,data in adjusted.graph.nodes(data=True):
        target=history[data["layer"]];cell=data["cell"]
        if (cell.longitudinal.buffer(1e-8).covers(Point(target.x,target.vx))
                and cell.lateral.buffer(1e-8).covers(Point(target.y,target.vy))):nodes.append(node)
    graph=adjusted.graph.subgraph(nodes).copy()
    center=LineString([(-100,-9),(1100,-9)]);references=layer_regions(adjusted.graph);weights=CostWeights(*config["alpha"])
    search=dynamic_programming(graph,weights,center,references)
    default_nodes=[]
    for cell_record in original["raw"]:
        matches=[node for node,data in adjusted.graph.nodes(data=True) if data["layer"]==cell_record["layer"]
                 and abs(data["cell"].longitudinal.centroid.x-cell_record["x"])<1e-8
                 and abs(data["cell"].longitudinal.centroid.y-cell_record["v"])<1e-8
                 and abs(data["cell"].lateral.centroid.x-cell_record["y"])<1e-8
                 and abs(data["cell"].lateral.centroid.y-cell_record["vy"])<1e-8]
        if matches:default_nodes.append(matches[0])
    default_cost=sum(subcorridor_cost(adjusted.graph.nodes[a]["cell"],adjusted.graph.nodes[b]["cell"],
                     references[adjusted.graph.nodes[b]["layer"]],center,weights) for a,b in zip(default_nodes,default_nodes[1:]))
    corridor={item["layer"]:from_wkt(item["wkt"]) for item in original["continuous_corridor"]}
    inside=bool(search.chain) and all(corridor[graph.nodes[node]["layer"]].buffer(1e-8).covers(graph.nodes[node]["cell"].position)
                                     for node in search.chain)
    out=ROOT/"docs/reproduction_20261103/partA/alternative.json"
    save(out,{"command":sys.argv,"seed":10000,"commit":commit(),"source_sha256":hashes(),
              "definition":"keep the accepted initial plan longitudinal controls, set ay=0 from measured initial state; full current restrictions",
              "continuous_valid_legacy":bool(valid),"continuous_valid_conservative":bool(conservative),
              "alternative_chain_exists":bool(search.chain),"alternative_chain_cost":search.cost if search.chain else None,
              "default_chain_cost":default_cost,"matched_default_nodes":len(default_nodes),
              "alternative_chain_inside_selected_area_corridor":inside,
              "controls":controls,"states":[[s.time,*s.vector()] for s in history],
              "scope":"one horizon counterfactual; does not establish full-route execution or global optimality"})
    record("Part A/alternative","DONE","python tools/probes/construction_alternative.py",str(out))
    print(bool(valid),bool(conservative),bool(search.chain),search.cost,default_cost)


if __name__=="__main__":main()
