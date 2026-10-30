"""Closed-world instance checks for Eq. 1-10; not a general OWL reasoner.

OWL's open-world existential restrictions do not themselves reject missing
observations. These diagnostics check the explicit supported scene witnesses.
"""
import math
from rdflib import RDF,RDFS,Literal,XSD
from .knowledge import K


def validate_instances(knowledge):
    graph=knowledge.static+knowledge.dynamic;issues=[];counts={str(i):0 for i in range(1,11)}
    def instances(cls):
        classes={cls,*graph.transitive_subjects(RDFS.subClassOf,cls)}
        return set(s for c in classes for s in graph.subjects(RDF.type,c))
    def witness(subject,predicate,cls):
        return any(value in instances(cls) for value in graph.objects(subject,predicate))
    def check(eq,subject,valid,detail):
        counts[str(eq)]+=1
        if not valid:issues.append({'equation':eq,'subject':str(subject),'missing_or_invalid':detail})
    for s in instances(K.Vehicle):
        check(1,s,witness(s,K.locatedAt,K.Position) and witness(s,K.hasSpeed,K.Speed),'typed Position and Speed witnesses')
    for s in instances(K.Lane):
        check(2,s,any(witness(s,K[p],K.Lane) for p in ['hasNextLane','hasPreviousLane','hasLeftLane','hasRightLane']),
              'one typed next/previous/left/right lane (union, not all four)')
    for s in instances(K.LaneSlice):
        width=graph.value(s,K.laneSliceHasWidth)
        try:numeric=width is not None and math.isfinite(float(width)) and float(width)>0
        except (ValueError,TypeError):numeric=False
        check(3,s,witness(s,K.sliceOfLane,K.Lane) and witness(s,K.hasLaneMarking,K.LaneMarking) and numeric,
              'inverse laneHasSlice, real width, typed LaneMarking')
    stops=instances(K.StopArea)
    for s in stops:
        check(4,s,any(s in instances(K[c]) for c in ['TrafficLightStopArea','YieldStopArea','StopSignArea']),
              'member of one of the three stop-area subclasses')
    for s in instances(K.Walkway):check(5,s,witness(s,K.walkwayIsNextTo,K.Lane),'typed adjacent Lane')
    for s in instances(K.PedCrossing):
        values=set(graph.objects(s,K.connectsWalkways));typed=values&instances(K.Walkway)
        check(6,s,len(typed)<=2 and typed==values,'at most two distinct typed walkway endpoints; zero is permitted by Eq. 6')
    for s in instances(K.Intersection):
        check(7,s,witness(s,K.hasLane,K.Lane) and witness(s,K.controlledBy,K.TrafficLight),'Lane and TrafficLight witnesses')
    for s in instances(K.TrafficLight):
        check(8,s,witness(s,K.controls,K.Intersection) and witness(s,K.hasCurrentColor,K.TrafficLightColor)
              and witness(s,K.hasFutureColor,K.TrafficLightColor),'Intersection and typed current/future color witnesses')
    for s in instances(K.RoadBlock):check(9,s,any(v in (K.Construction,K.Accident) for v in graph.objects(s,K.hasType)),
                                        'hasType resource Construction or Accident, not a string')
    for s in instances(K.SpeedLimitZone):
        value=graph.value(s,K.hasSpeedLimitValue)
        check(10,s,witness(s,K.hasSpeedLimit,K.SpeedLimit) and isinstance(value,Literal) and value.datatype==XSD.integer,
              'typed SpeedLimit and integer source limit; fractional SI values need an integer source/unit')
    return {'instance_counts_by_equation':counts,'issues':issues,'valid':not issues,
            'scope':'explicit scene witness validation only; no unrestricted OWL-DL inference or unknown-fact invention'}
