"""Semantic facts -> geometry-aware SPARQL -> operational restrictions.

No serialized Constraint records are accepted. Geometry functions operate on
GeoSPARQL WKT literals inside SPARQL FILTER expressions. No general OWL-DL
reasoner is claimed: the supported semantic rules are explicit SPARQL queries.
"""
from dataclasses import dataclass
import math
from pathlib import Path
from functools import lru_cache
from rdflib import Graph, Dataset, Namespace, Literal, RDF, XSD
from rdflib.plugins.sparql.operators import register_custom_function
from rdflib.plugins.sparql import prepareQuery
from shapely import from_wkt

K=Namespace('https://sumo-kars.local/research#')
GEO=Namespace('http://www.opengis.net/ont/geosparql#')
GEOF=Namespace('http://www.opengis.net/def/function/geosparql/')
SF=Namespace('http://www.opengis.net/ont/sf#')
ROOT=Path(__file__).resolve().parents[2]


@lru_cache(maxsize=2048)
def _wkt_geometry(text):return from_wkt(text)


@lru_cache(maxsize=32)
def _prepared_query(text):return prepareQuery(text)


def _within(a,b):
    return Literal(_wkt_geometry(str(a)).within(_wkt_geometry(str(b))))


register_custom_function(GEOF.sfWithin,_within,override=True)
register_custom_function(GEOF.sfIntersects,lambda a,b:Literal(_wkt_geometry(str(a)).intersects(_wkt_geometry(str(b)))),override=True)


@dataclass(frozen=True)
class Restriction:
    kind: str
    region: object
    source: str
    # Prohibited longitudinal velocity interval, lower endpoint open for a cap.
    prohibited_velocity: tuple[float,float] | None = None
    active: tuple[float,float] | None = None
    protected: bool = False
    category: str = 'infrastructure'


class ResearchKnowledge:
    def __init__(self):
        self.dataset=Dataset()
        self.static=self.dataset.graph(K.static)
        self.static.parse(ROOT/'knowledge_graph/ontology/research.ttl')
        self.static.bind('k',K);self.static.bind('geo',GEO)
        self.sequence=K.sequence
        self.static.add((self.sequence,RDF.type,K.SequentialScene))
        self.counter=0;self.current=None;self.previous=None;self.queries=[]
        self.begin_frame(0.)

    def begin_frame(self,time):
        if not math.isfinite(time):raise ValueError('Scene time must be finite')
        self.previous=self.current;self.counter+=1;self.current=K[f'frame_{self.counter}']
        self.dynamic=self.dataset.graph(self.current)
        for triple in [(self.current,RDF.type,K.FrameScene),(self.current,K.timestamp,Literal(time)),
                       (self.sequence,K.hasFrame,self.current)]:self.dynamic.add(triple)
        if self.previous:self.dynamic.add((self.current,K.previousFrame,self.previous))

    def _geometry(self,graph,subject,geometry):
        if geometry.is_empty or not geometry.is_valid:raise ValueError('Invalid semantic geometry')
        node=K[str(subject).split('#')[-1]+'_geometry']
        graph.add((subject,K.hasBoundary,node));graph.add((subject,K.hasShape,node))
        graph.add((node,RDF.type,SF.Geometry))
        graph.set((node,GEO.asWKT,Literal(geometry.wkt,datatype=GEO.wktLiteral)))

    def add_lane_slice(self,name,geometry,width,lane='main'):
        if not math.isfinite(width) or width<=0:raise ValueError('Invalid lane width')
        node=K[name];road_lane=K[lane]
        self.static.add((road_lane,RDF.type,K.Lane));self.static.add((node,RDF.type,K.LaneSlice))
        self.static.add((road_lane,K.laneHasSlice,node));self.static.add((node,K.sliceOfLane,road_lane))
        self.static.add((node,K.laneSliceHasWidth,Literal(width)));self._geometry(self.static,node,geometry)

    def add_speed_zone(self,name,geometry,cap,active=None,dynamic=False):
        if not math.isfinite(cap) or cap<0:raise ValueError('Invalid speed cap')
        graph=self.dynamic if dynamic else self.static;node=K[name]
        graph.add((node,RDF.type,K.SpeedLimitZone));graph.set((node,K.hasSpeedLimitValue,Literal(cap)))
        speed=K[name+'_speed_limit'];graph.add((speed,RDF.type,K.SpeedLimit))
        graph.set((speed,K.value,Literal(cap)));graph.set((node,K.hasSpeedLimit,speed))
        self._geometry(graph,node,geometry);self._time(graph,node,active)

    def add_vehicle(self,name,state,length,width,horizon,dt):
        from shapely.geometry import box,Point
        vehicle=K[name];position=K[name+'_position'];speed=K[name+'_speed']
        for triple in [(vehicle,RDF.type,K.Vehicle),(vehicle,K.locatedAt,position),
                       (position,RDF.type,K.Position),(vehicle,K.hasSpeed,speed),(speed,RDF.type,K.Speed),
                       (speed,K.value,Literal(math.hypot(state.vx,state.vy))),
                       (vehicle,K.velocityX,Literal(state.vx)),(vehicle,K.velocityY,Literal(state.vy))]:
            self.dynamic.add(triple)
        self._geometry(self.dynamic,position,Point(state.x,state.y))
        # Input facts are measured state and explicit constant-velocity prediction
        # geometries, not operational Constraint objects. Prediction assumption
        # is recorded and remains distinct from semantic restriction extraction.
        self.dynamic.add((vehicle,K.predictionModel,Literal('constant velocity')))
        for k in range(horizon+1):
            t=k*dt;x=state.x+state.vx*t;y=state.y+state.vy*t
            self.add_obstacle(f'{name}_occupancy_{k}',box(x-length,y-width/2,x,y+width/2),
                              (state.time+t-dt/2,state.time+t+dt/2),'vehicle')

    def add_obstacle(self,name,geometry,active=None,category='construction',dynamic=True):
        graph=self.dynamic if dynamic else self.static;node=K[name]
        cls={'vehicle':K.Vehicle,'passenger':K.PassengerVehicle,'pedestrian':K.Pedestrian,
             'marking':K.LaneMarking}.get(category,K.RoadBlock)
        graph.add((node,RDF.type,cls));graph.add((node,K.hasType,Literal(category)))
        self._geometry(graph,node,geometry);self._time(graph,node,active)

    @staticmethod
    def _time(graph,node,active):
        if active is not None:
            a,b=active
            if not math.isfinite(a) or not math.isfinite(b) or a>=b:raise ValueError('Invalid active interval')
            graph.set((node,K.begin,Literal(a)));graph.set((node,K.finish,Literal(b)))

    def add_signal(self,name,stop_region,current_color,schedule):
        light=K[name];self.dynamic.add((light,RDF.type,K.TrafficLight))
        self.dynamic.add((light,K.hasCurrentColor,Literal(current_color)))
        for i,(begin,end,color) in enumerate(schedule):
            phase=K[f'{name}_phase_{i}'];self.dynamic.add((light,K.hasFutureColor,phase))
            self.dynamic.add((phase,K.hasCurrentColor,Literal(color)))
            self._time(self.dynamic,phase,(begin,end))
            # Keep semantic stop geometry for every phase. Whether it prohibits
            # motion is derived from the CURRENT graph phase facts in SPARQL,
            # so editing a phase cannot leave a stale Python-derived red area.
            stop=K[f'{name}_stop_{i}'];self.dynamic.add((stop,RDF.type,K.TrafficLightStopArea))
            self.dynamic.add((stop,K.controlledBy,light));self.dynamic.add((stop,K.hasPhase,phase))
            self._time(self.dynamic,stop,(begin,end));self._geometry(self.dynamic,stop,stop_region)

    def query(self,text):
        self.queries.append(text)
        # The active frame is joined with static facts; historical frame facts
        # remain in named graphs but cannot leak old obstacle positions.
        return list((self.static+self.dynamic).query(_prepared_query(text)))

    def restrictions(self):
        prefixes=f'PREFIX k: <{K}> PREFIX geo: <{GEO}> PREFIX geof: <{GEOF}>'
        self.queries=[];result=[]
        query=prefixes+'''
        SELECT DISTINCT ?zone ?zoneShape ?cap ?begin ?finish WHERE {
          ?slice a k:LaneSlice; k:hasBoundary/geo:asWKT ?sliceShape .
          ?zone a k:SpeedLimitZone; k:hasBoundary/geo:asWKT ?zoneShape; k:hasSpeedLimitValue ?cap .
          FILTER(geof:sfWithin(?sliceShape,?zoneShape) || geof:sfIntersects(?sliceShape,?zoneShape))
          OPTIONAL { ?zone k:begin ?begin; k:finish ?finish }
        }'''
        for source,wkt,cap,begin,finish in self.query(query):
            active=(float(begin),float(finish)) if begin is not None else None
            result.append(Restriction('spatial_temporal_speed' if active else 'spatial_speed',
                from_wkt(str(wkt)),str(source),(float(cap),math.inf),active))
        query=prefixes+'''
        SELECT DISTINCT ?entity ?type ?shape ?begin ?finish ?role ?phaseBegin ?phaseFinish WHERE {
          VALUES ?type { k:RoadBlock k:Vehicle k:PassengerVehicle k:Pedestrian k:LaneMarking k:TrafficLightStopArea }
          ?entity a ?type; k:hasBoundary/geo:asWKT ?shape .
          OPTIONAL { ?entity k:begin ?begin; k:finish ?finish }
          OPTIONAL { ?entity k:hasType ?role }
          OPTIONAL { ?entity k:hasPhase ?phase .
                     ?phase k:hasCurrentColor ?phaseColor; k:begin ?phaseBegin; k:finish ?phaseFinish }
          FILTER(?type != k:TrafficLightStopArea || !BOUND(?phaseColor) || LCASE(STR(?phaseColor)) IN ("r", "y"))
        }'''
        for source,kind,wkt,begin,finish,role,phase_begin,phase_finish in self.query(query):
            if phase_begin is not None:begin,finish=phase_begin,phase_finish
            active=(float(begin),float(finish)) if begin is not None else None
            stop=kind==K.TrafficLightStopArea
            result.append(Restriction('spatial_temporal_speed' if stop else 'spatial_temporal' if active else 'spatial',
                from_wkt(str(wkt)),str(source),(0.,math.inf) if stop else None,active,
                kind in (K.Vehicle,K.PassengerVehicle,K.Pedestrian),
                str(role) if kind==K.RoadBlock and role is not None else str(kind).split('#')[-1]))
        return result
