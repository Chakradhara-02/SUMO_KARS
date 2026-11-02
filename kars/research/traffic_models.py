"""IDM and full MOBIL equations for background traffic, independent of SUMO LC.

References: Treiber/Hennecke/Helbing (2000); Kesting/Treiber/Helbing (2007).
https://traffic-simulation.de/info/info_IDM.html
https://traffic-simulation.de/info/info_MOBIL
Parameters below are declared reconstruction choices, not KARS author values.
"""
from dataclasses import dataclass,replace
import math


@dataclass(frozen=True)
class IDMParameters:
    desired_speed: float = 16.
    time_headway: float = 1.5
    minimum_gap: float = 2.
    acceleration: float = 1.5
    comfortable_braking: float = 2.
    exponent: float = 4.

    def __post_init__(self):
        if not all(math.isfinite(v) and v>0 for v in vars(self).values()):raise ValueError('IDM parameters must be positive and finite')


def idm_acceleration(speed,leader_speed=None,gap=math.inf,parameters=None):
    p=parameters or IDMParameters()
    if not math.isfinite(speed) or speed<0:raise ValueError('Invalid IDM speed')
    free=p.acceleration*(1-(speed/p.desired_speed)**p.exponent)
    if leader_speed is None:return free
    if not math.isfinite(leader_speed) or leader_speed<0 or gap<=0 or math.isnan(gap):raise ValueError('Invalid leader/gap')
    desired=p.minimum_gap+max(0.,speed*p.time_headway+speed*(speed-leader_speed)/(2*math.sqrt(p.acceleration*p.comfortable_braking)))
    return free-p.acceleration*(desired/gap)**2


@dataclass(frozen=True)
class MOBILDecision:
    allowed: bool
    safe: bool
    net_incentive: float


def mobil_decision(ego_before,ego_after,old_follower_before=0.,old_follower_after=0.,
                   new_follower_before=0.,new_follower_after=0.,politeness=.3,
                   threshold=.2,safe_braking=4.,bias=0.):
    values=(ego_before,ego_after,old_follower_before,old_follower_after,new_follower_before,new_follower_after,
            politeness,threshold,safe_braking,bias)
    if not all(math.isfinite(v) for v in values) or politeness<0 or threshold<0 or safe_braking<=0:
        raise ValueError('Invalid MOBIL parameters/accelerations')
    safe=new_follower_after>=-safe_braking
    gain=ego_after-ego_before+politeness*(old_follower_after-old_follower_before+new_follower_after-new_follower_before)-threshold+bias
    return MOBILDecision(bool(safe and gain>0),safe,gain)


class IDMMOBILController:
    """TraCI actuator adapter; SUMO still enforces independent safety limits."""
    def __init__(self,parameters=None,politeness=.3,threshold=.2,safe_braking=4.,cooldown=3.,
                 crosswalk_speed=5.,road_cap=None,paper_markings=False,construction=False,lateral_occupancy=False,
                 paper_solid_boundary=True):
        self.parameters=parameters or IDMParameters();self.politeness=politeness
        self.threshold=threshold;self.safe_braking=safe_braking;self.cooldown=cooldown
        self.last_change={};self.records=[]
        self.crosswalk_speed=crosswalk_speed;self.road_cap=road_cap
        self.paper_markings=paper_markings;self.construction=construction
        self.lateral_occupancy=lateral_occupancy;self.lane_centers={}
        self.paper_solid_boundary=paper_solid_boundary

    def step(self,connection,vehicles,now,dt,external_obstacles=()):
        main=[v for v in vehicles if v.road_id in ('in','out')]
        def neighbors(vehicle,lane):
            if self.lateral_occupancy:
                key=(vehicle.road_id,lane)
                if key not in self.lane_centers:
                    shape=connection.lane.getShape(f'{vehicle.road_id}_{lane}')
                    self.lane_centers[key]=(shape[0][1],connection.lane.getWidth(f'{vehicle.road_id}_{lane}'))
                y,width=self.lane_centers[key]
                others=[v for v in main if v.vehicle_id!=vehicle.vehicle_id and abs(v.y-y)<(v.width+width)/2]
            else:others=[v for v in main if v.vehicle_id!=vehicle.vehicle_id and v.lane==lane]
            front=min((v for v in others if v.x>vehicle.x),key=lambda v:v.x,default=None)
            back=max((v for v in others if v.x<=vehicle.x),key=lambda v:v.x,default=None)
            return front,back
        def accel(vehicle,leader):
            p=replace(self.parameters,desired_speed=min(self.parameters.desired_speed,vehicle.speed_limit))
            if self.road_cap is not None:p=replace(p,desired_speed=min(p.desired_speed,self.road_cap))
            if self.crosswalk_speed is not None and vehicle.x<=450:
                anticipatory=math.sqrt(self.crosswalk_speed**2+2*p.comfortable_braking*max(0.,420-vehicle.x))
                if self.paper_markings:p=replace(p,desired_speed=min(p.desired_speed,anticipatory))
                elif 420<=vehicle.x:p=replace(p,desired_speed=min(p.desired_speed,5.))
            if 650<=vehicle.x<=800:p=replace(p,desired_speed=min(p.desired_speed,8.))
            gap=leader.x-leader.length-vehicle.x if leader else math.inf
            speed=leader.speed if leader else None
            tls=connection.vehicle.getNextTLS(vehicle.vehicle_id)
            if tls and tls[0][3].lower() in ('r','y') and tls[0][2]<gap:
                gap=max(1e-6,tls[0][2]);speed=0.
            for obstacle in external_obstacles:
                distance=obstacle['x']-obstacle['size']/2-vehicle.x
                if 0<distance<gap and abs(obstacle['y']-vehicle.y)<(obstacle['size']+vehicle.width)/2:
                    gap=distance;speed=0.
            if gap<=0:return -8.
            return idm_acceleration(vehicle.speed,speed,gap,p)
        for vehicle in main:
            if vehicle.vehicle_id in ('ego','lead','work_truck','temporary_barrier') or vehicle.vehicle_id.startswith('emergency_barrier'):continue
            connection.vehicle.setLaneChangeMode(vehicle.vehicle_id,512)
            leader,old_back=neighbors(vehicle,vehicle.lane);before=accel(vehicle,leader)
            command=max(0.,vehicle.speed+max(-8.,before)*dt)
            connection.vehicle.setSpeed(vehicle.vehicle_id,command)
            best=None
            blocked_marking=not self.paper_markings and not self.construction and 80<=vehicle.x<=140
            if now-self.last_change.get(vehicle.vehicle_id,-math.inf)>=self.cooldown and not blocked_marking:
                for lane in (vehicle.lane-1,vehicle.lane+1):
                    if not 0<=lane<connection.edge.getLaneNumber(vehicle.road_id):continue
                    if self.paper_markings and self.paper_solid_boundary and not self.construction and 360<=vehicle.x<=480 and min(lane,vehicle.lane)==0:continue
                    front,back=neighbors(vehicle,lane)
                    if front and front.x-front.length-vehicle.x<=self.parameters.minimum_gap:continue
                    if back and vehicle.x-vehicle.length-back.x<=self.parameters.minimum_gap:continue
                    decision=mobil_decision(before,accel(vehicle,front),
                        accel(old_back,vehicle) if old_back else 0.,accel(old_back,leader) if old_back else 0.,
                        accel(back,front) if back else 0.,accel(back,vehicle) if back else 0.,
                        self.politeness,self.threshold,self.safe_braking)
                    if decision.allowed and (best is None or decision.net_incentive>best[0]):best=(decision.net_incentive,lane)
            if best:
                connection.vehicle.changeLane(vehicle.vehicle_id,best[1],self.cooldown);self.last_change[vehicle.vehicle_id]=now
            self.records.append({'time':now,'vehicle':vehicle.vehicle_id,'model_acceleration':before,
                                 'command_speed':command,'target_lane':best[1] if best else vehicle.lane,
                                 'acceleration_saturated':before < -8.})
