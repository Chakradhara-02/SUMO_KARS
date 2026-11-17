"""Measure bound-entity SPARQL on one immutable archived graph."""
from pathlib import Path
import sys
import time
from statistics import median

from rdflib import Dataset,RDF

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from kars.research.knowledge import ResearchKnowledge,K,_prepared_query
from tools.campaigns.common import save,commit


def signature(rows):
    return sorted((r.kind,r.source,r.region.wkt,str(r.prohibited_velocity),str(r.active),
                   r.protected,r.category,str(r.motion),r.reference_time,str(r.acceleration)) for r in rows)


def main():
    source=ROOT/"results/raw/runtime_representative/construction_ngsim_small/KARS/10000/knowledge.trig"
    dataset=Dataset();dataset.parse(source)
    kg=ResearchKnowledge();kg.static=dataset.graph(K.static)
    kg.dynamic=max((g for g in dataset.graphs() if "frame_" in str(g.identifier)),key=lambda g:int(str(g.identifier).split("_")[-1]))
    original=kg.query
    types=[K[x] for x in ("RoadBlock","Vehicle","PassengerVehicle","VehicleOccupancy","PassengerVehicleOccupancy",
                        "Pedestrian","LaneMarking","Walkway","TrafficLightStopArea","StopSignArea","YieldStopArea")]
    def bound(text,graph=None):
        if "SELECT DISTINCT ?entity ?type ?shape" not in text:return original(text,graph)
        kg.queries.append(text)
        if graph is None:graph=kg.static+kg.dynamic
        entities=dict.fromkeys(s for kind in types for s in graph.subjects(RDF.type,kind))
        return [row for entity in entities for row in graph.query(_prepared_query(text),initBindings={"entity":entity})]
    timings={"original":[],"bound_entity":[]};results={}
    for repeat in range(4):
        for name,query in (("original",original),("bound_entity",bound)):
            kg.query=query
            started=time.perf_counter();rules=kg.restrictions();elapsed=time.perf_counter()-started
            results[name]=signature(rules)
            if repeat:timings[name].append(elapsed)
    out=ROOT/"docs/reproduction_20261103/partA/sparql_probe.json"
    save(out,{"command":sys.argv,"seed":10000,"commit":commit(),"source":str(source),
              "timings_s":timings,"median_s":{name:median(v) for name,v in timings.items()},
              "canonical_equivalence":results["original"]==results["bound_entity"]})
    print({name:median(v) for name,v in timings.items()},results["original"]==results["bound_entity"])


if __name__=="__main__":main()
