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
    # Geometry at reference_time, translated continuously with this velocity.
    motion: tuple[float,float] | None = None
    reference_time: float = 0.
    acceleration: tuple[float,float] | None = None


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
        self.static.add((node,K.laneSliceHasWidth,Literal(float(width),datatype=XSD.double)));self._geometry(self.static,node,geometry)

    def connect_lanes(self,source,target,relation='hasNextLane'):
        inverse={'hasNextLane':'hasPreviousLane','hasPreviousLane':'hasNextLane',
                 'hasLeftLane':'hasRightLane','hasRightLane':'hasLeftLane'}
        if relation not in inverse:raise ValueError('Unknown lane relationship')
        for name in [source,target]:
            if (K[name],RDF.type,K.Lane) not in self.static:raise ValueError('Unknown lane '+name)
        self.static.add((K[source],K[relation],K[target]))
        self.static.add((K[target],K[inverse[relation]],K[source]))

    def add_lane_marking(self,name,geometry,slices,solid=False,inferred=False):
        node=K[name];self.static.add((node,RDF.type,K.LaneMarking))
        self.static.set((node,K.prohibitsCrossing,Literal(bool(solid))))
        self.static.set((node,K.geometryInferredFromMap,Literal(bool(inferred))))
        self._geometry(self.static,node,geometry)
        for identifier in slices:
            if (K[identifier],RDF.type,K.LaneSlice) not in self.static:raise ValueError('Unknown lane slice')
            self.static.add((K[identifier],K.hasLaneMarking,node))

    def add_walkway(self,name,geometry,lane):
        if (K[lane],RDF.type,K.Lane) not in self.static:raise ValueError('Walkway requires a known adjacent lane')
        self.static.add((K[name],RDF.type,K.Walkway));self.static.add((K[name],K.walkwayIsNextTo,K[lane]))
        self._geometry(self.static,K[name],geometry)

    def add_crossing(self,name,geometry,walkways=(),speed_limit=None,speed_zone_name=None):
        endpoints=set(self.static.objects(K[name],K.connectsWalkways))|{K[w] for w in walkways}
        if len(endpoints)>2:raise ValueError('Eq. 6 permits at most two distinct walkways')
        for walkway in walkways:
            if (K[walkway],RDF.type,K.Walkway) not in self.static:raise ValueError('Unknown crossing walkway')
        self.static.add((K[name],RDF.type,K.PedCrossing));self._geometry(self.static,K[name],geometry)
        for walkway in walkways:self.static.add((K[name],K.connectsWalkways,K[walkway]))
        if speed_limit is not None:
            zone=speed_zone_name or name+'_limit';self.add_speed_zone(zone,geometry,speed_limit)
            self.static.add((K[name],K.hasSpeedLimitZone,K[zone]))

    def add_intersection(self,name,lanes,controller,geometry=None):
        if not lanes:raise ValueError('Eq. 7 intersection requires at least one lane')
        for lane in lanes:
            if (K[lane],RDF.type,K.Lane) not in self.static:raise ValueError('Unknown intersection lane')
            self.static.add((K[name],K.hasLane,K[lane]))
        self.static.add((K[name],RDF.type,K.Intersection))
        self.static.add((K[name],K.controlledBy,K[controller]));self.static.add((K[controller],K.controls,K[name]))
        if geometry is not None:self._geometry(self.static,K[name],geometry)

    def add_stop_area(self,name,geometry,kind='StopSignArea',active=None,cleared=False):
        if kind not in ('YieldStopArea','StopSignArea'):raise ValueError('Use add_signal for signal stop areas')
        self.dynamic.add((K[name],RDF.type,K[kind]));self._geometry(self.dynamic,K[name],geometry)
        self._time(self.dynamic,K[name],active)
        # Clearance is an explicit scene observation/decision, not inferred
        # from a class name. No author-specific yield/stop dwell policy assumed.
        self.dynamic.set((K[name],K.hasEgoClearance,Literal(bool(cleared))))

    def add_speed_zone(self,name,geometry,cap,active=None,dynamic=False,source_value=None,source_unit='m/s'):
        if not math.isfinite(cap) or cap<0:raise ValueError('Invalid speed cap')
        graph=self.dynamic if dynamic else self.static;node=K[name]
        value=cap if source_value is None else source_value
        if source_unit not in ('m/s','km/h'):raise ValueError('Unsupported speed-limit unit')
        converted=value/3.6 if source_unit=='km/h' else value
        if not math.isclose(converted,cap,rel_tol=1e-12,abs_tol=1e-12):raise ValueError('Source speed limit disagrees with SI cap')
        literal=Literal(int(value),datatype=XSD.integer) if float(value).is_integer() else Literal(float(value),datatype=XSD.double)
        graph.add((node,RDF.type,K.SpeedLimitZone));graph.set((node,K.hasSpeedLimitValue,literal))
        graph.set((node,K.speedLimitUnit,Literal(source_unit)))
        speed=K[name+'_speed_limit'];graph.add((speed,RDF.type,K.SpeedLimit))
        graph.set((speed,K.value,Literal(cap)));graph.set((node,K.hasSpeedLimit,speed))
        self._geometry(graph,node,geometry);self._time(graph,node,active)

    def publish_braking_intent(self,name,onset,deceleration,duration=2.,published=0.):
        """Explicit reconstruction: a V2V planned-action broadcast in SI units."""
        if not all(math.isfinite(v) for v in (onset,deceleration,duration,published)) or deceleration<=0 or duration<=0:
            raise ValueError('Invalid braking intent')
        message=K[name+'_braking_intent'];vehicle=K[name]
        self.dynamic.set((vehicle,K.hasBrakingIntent,message))
        self.dynamic.add((message,RDF.type,K.BrakingIntent))
        for predicate,value in ((K.onsetTime,onset),(K.plannedDeceleration,deceleration),
                                (K.brakingDuration,duration),(K.publishedAt,published)):
            self.dynamic.set((message,predicate,Literal(float(value))))
        self.dynamic.set((message,K.reconstruction,Literal(True)))

    def add_vehicle(self,name,state,length,width,horizon,dt,ego=False):
        from shapely.geometry import box,Point
        vehicle=K[name];position=K[name+'_position'];speed=K[name+'_speed']
        for triple in [(vehicle,RDF.type,K.Vehicle),(vehicle,K.locatedAt,position),
                       (position,RDF.type,K.Position),(vehicle,K.hasSpeed,speed),(speed,RDF.type,K.Speed),
                       (speed,K.value,Literal(math.hypot(state.vx,state.vy))),
                       (vehicle,K.velocityX,Literal(state.vx)),(vehicle,K.velocityY,Literal(state.vy))]:
            self.dynamic.add(triple)
        self._geometry(self.dynamic,position,Point(state.x,state.y))
        if ego:
            self.dynamic.add((vehicle,K.isEgo,Literal(True)));return
        for old in list(self.dynamic.subjects(K.forecastFor,vehicle)):
            self.dynamic.remove((old,None,None))
        query=f'''PREFIX k: <{K}> SELECT ?onset ?deceleration ?duration WHERE {{
          {vehicle.n3()} k:hasBrakingIntent ?intent .
          ?intent a k:BrakingIntent; k:onsetTime ?onset; k:plannedDeceleration ?deceleration;
                  k:brakingDuration ?duration . }}'''
        # No intent -> preserve the original constant-velocity path exactly.
        if self.dynamic.value(vehicle,K.hasBrakingIntent) is not None:
            rows=self.query(query)
            if len(rows)!=1:raise ValueError('Missing or ambiguous braking intent')
            from .intent import braking_intervals
            onset,deceleration,duration=map(float,rows[0])
            self.dynamic.set((vehicle,K.predictionModel,Literal('V2V braking intent; constant velocity before/after')))
            for k,(left,right,pose) in enumerate(braking_intervals(state,horizon,dt,onset,deceleration,duration)):
                x,y,vx,vy,ax,ay=pose;occupancy=K[f'{name}_occupancy_{k}']
                self.add_obstacle(f'{name}_occupancy_{k}',box(x-length,y-width/2,x,y+width/2),(left,right),'vehicle')
                for predicate,value in ((K.velocityX,vx),(K.velocityY,vy),(K.accelerationX,ax),
                                        (K.accelerationY,ay),(K.referenceTime,left)):
                    self.dynamic.set((occupancy,predicate,Literal(value)))
                self.dynamic.add((occupancy,K.forecastFor,vehicle))
            return
        # Input facts are measured state and explicit constant-velocity prediction
        # geometries, not operational Constraint objects. Prediction assumption
        # is recorded and remains distinct from semantic restriction extraction.
        self.dynamic.add((vehicle,K.predictionModel,Literal('constant velocity')))
        for k in range(horizon+1):
            t=k*dt;x=state.x+state.vx*t;y=state.y+state.vy*t
            self.add_obstacle(f'{name}_occupancy_{k}',box(x-length,y-width/2,x,y+width/2),
                              (state.time+t-dt/2,state.time+t+dt/2),'vehicle')
            occupancy=K[f'{name}_occupancy_{k}']
            self.dynamic.add((occupancy,K.forecastFor,vehicle))
            for predicate,value in ((K.velocityX,state.vx),(K.velocityY,state.vy),(K.referenceTime,state.time+t)):
                self.dynamic.add((occupancy,predicate,Literal(value)))

    def add_obstacle(self,name,geometry,active=None,category='construction',dynamic=True):
        graph=self.dynamic if dynamic else self.static;node=K[name]
        cls={'vehicle':K.VehicleOccupancy,'passenger':K.PassengerVehicleOccupancy,'pedestrian':K.Pedestrian,
             'marking':K.LaneMarking}.get(category,K.RoadBlock)
        graph.add((node,RDF.type,cls));graph.add((node,K.hasCategory,Literal(category)))
        if category in ('construction','accident'):
            graph.set((node,K.hasType,K.Construction if category=='construction' else K.Accident))
        if category=='marking':graph.set((node,K.prohibitsCrossing,Literal(True)))
        self._geometry(graph,node,geometry);self._time(graph,node,active)

    @staticmethod
    def _time(graph,node,active):
        if active is not None:
            a,b=active
            if not math.isfinite(a) or not math.isfinite(b) or a>=b:raise ValueError('Invalid active interval')
            graph.set((node,K.begin,Literal(a)));graph.set((node,K.finish,Literal(b)))

    def add_signal(self,name,stop_region,current_color,schedule):
        light=K[name];self.dynamic.add((light,RDF.type,K.TrafficLight))
        current=K[name+'_current_color'];self.dynamic.add((light,K.hasCurrentColor,current))
        self.dynamic.add((current,RDF.type,K.TrafficLightColor));self.dynamic.set((current,K.value,Literal(current_color)))
        if not self.static.value(light,K.controls):
            lanes=[]
            for slice_node in self.static.subjects(RDF.type,K.LaneSlice):
                shape=self.static.value(self.static.value(slice_node,K.hasBoundary),GEO.asWKT)
                lane=self.static.value(slice_node,K.sliceOfLane)
                if shape is not None and _wkt_geometry(str(shape)).intersects(stop_region):lanes.append(str(lane).split('#')[-1])
            if lanes:self.add_intersection(name+'_intersection',sorted(set(lanes)),name)
        for i,(begin,end,color) in enumerate(schedule):
            phase=K[f'{name}_phase_{i}'];self.dynamic.add((light,K.hasFutureColor,phase))
            self.dynamic.add((phase,RDF.type,K.TrafficLightColor));self.dynamic.add((phase,K.value,Literal(color)))
            self._time(self.dynamic,phase,(begin,end))
            # Keep semantic stop geometry for every phase. Whether it prohibits
            # motion is derived from the CURRENT graph phase facts in SPARQL,
            # so editing a phase cannot leave a stale Python-derived red area.
            stop=K[f'{name}_stop_{i}'];self.dynamic.add((stop,RDF.type,K.TrafficLightStopArea))
            self.dynamic.add((stop,K.controlledBy,light));self.dynamic.add((stop,K.hasPhase,phase))
            self._time(self.dynamic,stop,(begin,end));self._geometry(self.dynamic,stop,stop_region)

    def query(self,text,graph=None):
        self.queries.append(text)
        # The active frame is joined with static facts; historical frame facts
        # remain in named graphs but cannot leak old obstacle positions.
        if graph is None:
            graph=self.static+self.dynamic
        return list(graph.query(_prepared_query(text)))

    def restrictions(self):
        prefixes=f'PREFIX k: <{K}> PREFIX geo: <{GEO}> PREFIX geof: <{GEOF}> PREFIX xsd: <{XSD}>'
        self.queries=[];result=[]
        graph=self.static+self.dynamic
        query=prefixes+'''
        SELECT DISTINCT ?zone ?zoneShape ?cap ?begin ?finish WHERE {
          ?slice a k:LaneSlice; k:hasBoundary/geo:asWKT ?sliceShape .
          ?zone a k:SpeedLimitZone; k:hasBoundary/geo:asWKT ?zoneShape; k:hasSpeedLimitValue ?value .
          OPTIONAL { ?zone k:speedLimitUnit ?unit }
          BIND(IF(BOUND(?unit) && ?unit="km/h", xsd:double(?value)/3.6, xsd:double(?value)) AS ?cap)
          FILTER(geof:sfWithin(?sliceShape,?zoneShape) || geof:sfIntersects(?sliceShape,?zoneShape))
          OPTIONAL { ?zone k:begin ?begin; k:finish ?finish }
        }'''
        for source,wkt,cap,begin,finish in self.query(query,graph):
            active=(float(begin),float(finish)) if begin is not None else None
            result.append(Restriction('spatial_temporal_speed' if active else 'spatial_speed',
                _wkt_geometry(str(wkt)),str(source),(float(cap),math.inf),active))
        query=prefixes+'''
        SELECT DISTINCT ?entity ?type ?shape ?begin ?finish ?role ?phaseBegin ?phaseFinish ?blockType ?vx ?vy ?reference ?ax ?ay WHERE {
          VALUES ?type { k:RoadBlock k:Vehicle k:PassengerVehicle k:VehicleOccupancy k:PassengerVehicleOccupancy k:Pedestrian k:LaneMarking k:Walkway k:TrafficLightStopArea k:StopSignArea k:YieldStopArea }
          ?entity a ?type; k:hasBoundary/geo:asWKT ?shape .
          OPTIONAL { ?entity k:begin ?begin; k:finish ?finish }
          OPTIONAL { ?entity k:hasCategory ?role }
          OPTIONAL { ?entity k:hasType ?blockType }
          OPTIONAL { ?entity k:velocityX ?vx; k:velocityY ?vy; k:referenceTime ?reference }
          OPTIONAL { ?entity k:accelerationX ?ax; k:accelerationY ?ay }
          FILTER(?type != k:LaneMarking || NOT EXISTS { ?entity k:prohibitsCrossing false })
          FILTER(?type NOT IN (k:StopSignArea,k:YieldStopArea) || NOT EXISTS { ?entity k:hasEgoClearance true })
          OPTIONAL { ?entity k:hasPhase ?phase .
                     ?phase k:begin ?phaseBegin; k:finish ?phaseFinish .
                     OPTIONAL { ?phase k:value ?colorValue }
                     OPTIONAL { ?phase k:hasCurrentColor ?legacyColor }
                     BIND(COALESCE(?legacyColor,?colorValue) AS ?phaseColor) }
          FILTER(?type != k:TrafficLightStopArea || !BOUND(?phaseColor) || LCASE(STR(?phaseColor)) IN ("r", "y"))
        }'''
        for source,kind,wkt,begin,finish,role,phase_begin,phase_finish,block_type,vx,vy,reference,ax,ay in self.query(query,graph):
            if phase_begin is not None:begin,finish=phase_begin,phase_finish
            active=(float(begin),float(finish)) if begin is not None else None
            stop=kind in (K.TrafficLightStopArea,K.StopSignArea,K.YieldStopArea)
            category=(str(block_type).split('#')[-1].lower() if kind==K.RoadBlock and block_type in (K.Construction,K.Accident)
                      else 'RoadBlock' if kind==K.RoadBlock else str(kind).split('#')[-1].removesuffix('Occupancy'))
            result.append(Restriction(('spatial_temporal_speed' if active else 'spatial_speed') if stop else 'spatial_temporal' if active else 'spatial',
                _wkt_geometry(str(wkt)),str(source),(0.,math.inf) if stop else None,active,
                kind in (K.Vehicle,K.PassengerVehicle,K.VehicleOccupancy,K.PassengerVehicleOccupancy,K.Pedestrian,K.Walkway),
                category,(float(vx),float(vy)) if reference is not None else None,
                float(reference) if reference is not None else 0.,
                (float(ax),float(ay)) if ax is not None else None))
        return result
