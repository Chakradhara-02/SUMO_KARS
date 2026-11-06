"""Optional deterministic V2I packet channel, a reconstruction sensitivity."""
from copy import deepcopy
import math
import numpy as np


class InfrastructureChannel:
    def __init__(self,knowledge,delay=0.,loss=0.,update_hz=10.,seed=0):
        if (not all(math.isfinite(x) for x in (delay,loss,update_hz))
                or delay<0 or not 0<=loss<=1 or update_hz<=0):
            raise ValueError("Invalid infrastructure channel")
        self.knowledge=knowledge
        self.delay=delay;self.loss=loss;self.period=1/update_hz
        self.random=np.random.default_rng(seed)
        self.now=0.;self.next_publication={};self.pending=[];self.latest={};self.applied=set()
        self.events=[]

    def __getattr__(self,name):
        return getattr(self.knowledge,name)

    def begin_frame(self,time):
        self.now=time;self.applied=set()
        self.knowledge.begin_frame(time)

    def _publish(self,key,method,args,kwargs):
        if self.now+1e-10<self.next_publication.get(key,-math.inf):return
        self.next_publication[key]=self.now+self.period
        dropped=bool(self.random.random()<self.loss)
        self.events.append({"time":self.now,"entity":key,"event":"lost" if dropped else "sent",
                            "delivery_time":None if dropped else self.now+self.delay})
        if not dropped:
            self.pending.append((self.now+self.delay,key,method,deepcopy(args),deepcopy(kwargs),self.now))

    def _deliver(self,key):
        due=[p for p in self.pending if p[0]<=self.now+1e-10]
        self.pending=[p for p in self.pending if p[0]>self.now+1e-10]
        for packet in due:
            self.latest[packet[1]]=packet
            self.events.append({"time":self.now,"entity":packet[1],"event":"received","published":packet[-1]})
        if key not in self.latest or key in self.applied:return
        _,_,method,args,kwargs,published=self.latest[key]
        getattr(self.knowledge,method)(*args,**kwargs)
        self.applied.add(key)
        self.events.append({"time":self.now,"entity":key,"event":"used","age":self.now-published})

    def add_signal(self,name,*args,**kwargs):
        self._publish("signal:"+name,"add_signal",(name,*args),kwargs)

    def add_obstacle(self,name,*args,**kwargs):
        category=kwargs.get("category",args[2] if len(args)>2 else "construction")
        if category not in ("construction","accident"):
            self.knowledge.add_obstacle(name,*args,**kwargs)
        else:self._publish("work:"+name,"add_obstacle",(name,*args),kwargs)

    def publish_braking_intent(self,name,*args,**kwargs):
        self._publish("intent:"+name,"publish_braking_intent",(name,*args),kwargs)

    def add_vehicle(self,name,*args,**kwargs):
        if name=="lead":self._deliver("intent:"+name)
        self.knowledge.add_vehicle(name,*args,**kwargs)

    def finalize_frame(self):
        for key in sorted({*self.latest,*(p[1] for p in self.pending)}):
            if not key.startswith("intent:"):self._deliver(key)
