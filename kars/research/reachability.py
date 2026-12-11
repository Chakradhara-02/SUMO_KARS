"""Eq. 14-19, separable exact linear input sets and geometric offline cells.

Each axis has a convex polygon in (position, velocity); their Cartesian product
is a four-dimensional sub-RS. Partitioning uses position strips of grid metres.
The full transition is the Boolean Kronecker product of the two stored axial
relations. This factorization is exact for the independent input intervals in
Eq. 11, and avoids enumerating four-dimensional control corners offline.
"""
from dataclasses import dataclass
from functools import cached_property,lru_cache
from pathlib import Path
from itertools import product
import hashlib
import json
import math
import numpy as np
import networkx as nx
from shapely import affinity
from shapely.geometry import Point, MultiPoint, Polygon, LineString, box, mapping, shape
from .dynamics import PointMassModel, PointState, StateBounds, InputBounds


class OfflineDataUnavailable(RuntimeError):
    pass


def vertices(geometry):
    if geometry.is_empty:
        return np.empty((0,2))
    if geometry.geom_type == 'Polygon':
        return np.asarray(geometry.exterior.coords[:-1], dtype=float)
    if geometry.geom_type in ('LineString','Point'):
        return np.asarray(geometry.coords, dtype=float)
    raise ValueError('Expected one convex axial geometry')


def axial_parts(geometry):
    """Preserve each primitive of an axial intersection as an alternative.

    GEOS can return collections with boundary fragments even when intersecting
    convex inputs. Never bridge components with a hull or drop small fragments.
    """
    if geometry.is_empty:return []
    if geometry.geom_type in ('Polygon','LineString','Point'):return [geometry]
    return [part for component in geometry.geoms for part in axial_parts(component)]


def advance_axis(geometry, dt, lower, upper):
    """Exact A_axis P (+) B_axis [lower,upper], including degenerate sets."""
    v = vertices(geometry)
    base = v @ np.array([[1,0],[dt,1]], dtype=float)
    b = np.array([dt*dt/2,dt])
    return MultiPoint(np.vstack([base+b*lower,base+b*upper])).convex_hull


@dataclass(frozen=True)
class InputEffectSet:
    """Four-dimensional zonotope c + G[-1,1]^m, no physical speed clipping."""
    center: np.ndarray
    generators: np.ndarray

    def support(self, direction):
        d = np.asarray(direction,dtype=float)
        if d.shape != (4,) or not np.all(np.isfinite(d)):
            raise ValueError('Expected a finite four-dimensional support direction')
        return float(d @ self.center + np.abs(d @ self.generators).sum())

    def project(self, model, initial, steps):
        return self.project_initial_box(model,initial.vector(),initial.vector(),steps)

    def project_initial_box(self,model,lower,upper,steps):
        """Eq. 14-15 for a four-state box P, before physical state pruning.

        Native planning observes a singleton P. This additional exact zonotope
        API supports bounded initial uncertainty without convexifying a union
        of disconnected sets or falsely claiming uncertain-root graph control.
        """
        lo,hi=np.asarray(lower,dtype=float),np.asarray(upper,dtype=float)
        if lo.shape!=(4,) or hi.shape!=(4,) or not np.all(np.isfinite([lo,hi])) or np.any(lo>hi):
            raise ValueError('Expected finite ordered four-state initial bounds')
        if not isinstance(steps,int) or steps<0:raise ValueError('Nonnegative integer horizon required')
        image=np.linalg.matrix_power(model.A,steps);radius=(hi-lo)/2
        G=self.generators.copy()
        if np.any(radius):G=np.hstack([G,(image@np.diag(radius))[:,radius>0]])
        return InputEffectSet(self.center+image@((lo+hi)/2),G)


def input_effect(model, steps):
    if not isinstance(steps,int) or steps < 0:
        raise ValueError('steps must be a nonnegative integer')
    lo,hi = np.array(model.inputs.lower),np.array(model.inputs.upper)
    middle,radius = (lo+hi)/2,(hi-lo)/2
    center = np.zeros(4); generators = []
    for j in range(steps):
        image = np.linalg.matrix_power(model.A,j) @ model.B
        center += image @ middle
        generators.append(image @ np.diag(radius))
    return InputEffectSet(center,np.hstack(generators) if generators else np.empty((4,0)))


def _partition(geometry, grid):
    lo,_,hi,_ = geometry.bounds
    if hi-lo < 1e-12:
        return {math.floor((lo+hi)/2/grid+.5): geometry}
    first,last = math.floor(lo/grid+.5),math.ceil(hi/grid+.5)-1
    extent = max(abs(geometry.bounds[1]),abs(geometry.bounds[3]))+1
    cells = {}
    for index in range(first,last+1):
        part = geometry.intersection(box((index-.5)*grid,-extent,(index+.5)*grid,extent))
        if not part.is_empty:
            cells[index] = part
    return cells


def _axis_offline(dt, steps, grid, lo, hi):
    entire = Point(0,0); layers = [{0:entire}]; transitions = []
    for _ in range(steps):
        entire = advance_axis(entire,dt,lo,hi)
        following = _partition(entire,grid)
        links = []
        for parent,cell in layers[-1].items():
            reachable = advance_axis(cell,dt,lo,hi)
            a,b,c,d = reachable.bounds
            for child,target in following.items():
                e,f,g,h = target.bounds
                if c < e-1e-10 or g < a-1e-10 or d < f-1e-10 or h < b-1e-10:
                    continue
                if reachable.intersects(target) or reachable.distance(target)<1e-10:
                    links.append((parent,child))
        layers.append(following);transitions.append(tuple(links))
    return tuple(layers),tuple(transitions)


@lru_cache(maxsize=8192)
def geometry_bounds(geometry):
    """Shapely geometries are immutable; axial polygons are shared by cells."""
    return geometry.bounds


@lru_cache(maxsize=8192)
def _translated_cell(geometry,offset_hex,velocity_hex,bound):
    """Reuse an immutable axial projection, including its exact signed floats."""
    cell=affinity.translate(geometry,float.fromhex(offset_hex),float.fromhex(velocity_hex))
    if bound is not None:
        left,_,right,_=cell.bounds
        cell=cell.intersection(box(left-1,bound[0],right+1,bound[1]))
    return cell


@dataclass(frozen=True)
class SubReachableSet:
    step: int
    index: tuple[int,int]
    longitudinal: object
    lateral: object

    @cached_property
    def position_bounds(self):
        a,b=geometry_bounds(self.longitudinal),geometry_bounds(self.lateral)
        # Match position's existing degeneracy convention exactly: a strip
        # narrower than 1e-12 is represented at its lower coordinate.
        return a[0],b[0],a[0] if abs(a[2]-a[0])<1e-12 else a[2],b[0] if abs(b[2]-b[0])<1e-12 else b[2]

    @cached_property
    def position(self):
        a,b = geometry_bounds(self.longitudinal),geometry_bounds(self.lateral)
        if abs(a[2]-a[0])<1e-12 and abs(b[2]-b[0])<1e-12:
            return Point(a[0],b[0])
        if abs(a[2]-a[0])<1e-12:
            return LineString([(a[0],b[0]),(a[0],b[2])])
        if abs(b[2]-b[0])<1e-12:
            return LineString([(a[0],b[0]),(a[2],b[0])])
        return box(a[0],b[0],a[2],b[2])

    @cached_property
    def velocity_intervals(self):
        a,b=geometry_bounds(self.longitudinal),geometry_bounds(self.lateral)
        return ((a[1],a[3]),(b[1],b[3]))


class OfflineReachability:
    schema = 2

    def __init__(self, dt, steps, grid, inputs, axes):
        self.dt,self.steps,self.grid,self.inputs,self.axes = dt,steps,grid,inputs,axes

    @classmethod
    def build(cls, model, steps=30, grid=1.):
        if not isinstance(steps,int) or steps < 1:
            raise ValueError('steps must be a positive integer')
        if not math.isfinite(grid) or grid<=0:
            raise ValueError('grid must be finite and positive')
        axes = tuple(_axis_offline(model.dt,steps,grid,lo,hi)
                     for lo,hi in zip(model.inputs.lower,model.inputs.upper))
        return cls(model.dt,steps,float(grid),model.inputs,axes)

    def _payload(self):
        return {'schema':self.schema,'position_grid':'cells centred on integer grid coordinates',
                'dt':self.dt,'steps':self.steps,'grid':self.grid,
                'inputs':{'lower':self.inputs.lower,'upper':self.inputs.upper},
                'axes':[{'layers':[{str(k):mapping(v) for k,v in layer.items()} for layer in layers],
                         'transitions':links} for layers,links in self.axes]}

    def save(self,path):
        path = Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        payload = self._payload()
        encoded = json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False)
        wrapper = {'sha256':hashlib.sha256(encoded.encode()).hexdigest(),'payload':payload}
        path.write_text(json.dumps(wrapper,separators=(',',':'),allow_nan=False),encoding='utf-8')

    @classmethod
    def load(cls,path, model=None, steps=None, grid=None):
        try:
            wrapper = json.loads(Path(path).read_text(encoding='utf-8'))
            payload = wrapper['payload']
            encoded = json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False)
            if hashlib.sha256(encoded.encode()).hexdigest()!=wrapper['sha256']:
                raise ValueError('Offline checksum mismatch')
            if payload['schema']!=cls.schema:
                raise ValueError('Unsupported offline schema')
            inputs = InputBounds(tuple(payload['inputs']['lower']),tuple(payload['inputs']['upper']))
            if model and (model.dt!=payload['dt'] or model.inputs!=inputs):
                raise ValueError('Offline model/input mismatch')
            if steps is not None and steps!=payload['steps'] or grid is not None and grid!=payload['grid']:
                raise ValueError('Offline discretization mismatch')
            if len(payload['axes'])!=2:
                raise ValueError('Missing offline axis')
            axes = []
            for axis in payload['axes']:
                layers = tuple({int(k):shape(v) for k,v in layer.items()} for layer in axis['layers'])
                links = tuple(tuple(tuple(pair) for pair in layer) for layer in axis['transitions'])
                if len(layers)!=payload['steps']+1 or len(links)!=payload['steps']:
                    raise ValueError('Missing offline layers/transitions')
                for k,edges in enumerate(links):
                    if not edges or any(a not in layers[k] or b not in layers[k+1] for a,b in edges):
                        raise ValueError('Invalid offline transition relation')
                axes.append((layers,links))
            return cls(payload['dt'],payload['steps'],payload['grid'],inputs,tuple(axes))
        except (OSError,ValueError,KeyError,TypeError) as error:
            raise OfflineDataUnavailable(f'Rebuild the required offline reachability cache: {error}') from error

    def project(self, initial, states=None):
        """Translate cached cells by free evolution; retain the stored T relation.

        Optional physical velocity bounds intersect projected axial polygons.
        Edge existence still describes region-to-region possibilities; a graph
        path is not a proof of a single compatible continuous state history.
        Trajectory optimization must independently enforce dynamics.
        """
        graph = nx.DiGraph()
        axis_layers = []
        for axis,offset,velocity in zip(self.axes,[initial.x,initial.y],[initial.vx,initial.vy]):
            layers = []
            i=len(axis_layers);bound=None if states is None else (states.velocity_lower[i],states.velocity_upper[i])
            velocity_hex=float(velocity).hex()
            for k,layer in enumerate(axis[0]):
                translated = {};offset_hex=float(offset+k*self.dt*velocity).hex()
                for index,geometry in layer.items():
                    cell=_translated_cell(geometry,offset_hex,velocity_hex,bound)
                    if not cell.is_empty:translated[index] = cell
                layers.append(translated)
            axis_layers.append(layers)
        for k in range(self.steps+1):
            for i,j in product(axis_layers[0][k],axis_layers[1][k]):
                cell = SubReachableSet(k,(i,j),axis_layers[0][k][i],axis_layers[1][k][j])
                graph.add_node((k,i,j),cell=cell,layer=k,time=initial.time+k*self.dt)
        for k in range(self.steps):
            # Filter each independent axis once, rather than look up both
            # full 4D nodes for every Cartesian edge (hundreds of thousands).
            xlinks=[(a,b) for a,b in self.axes[0][1][k] if a in axis_layers[0][k] and b in axis_layers[0][k+1]]
            ylinks=[(c,d) for c,d in self.axes[1][1][k] if c in axis_layers[1][k] and d in axis_layers[1][k+1]]
            graph.add_edges_from(((k,a,c),(k+1,b,d)) for (a,b),(c,d) in product(xlinks,ylinks))
        graph.graph.update(initial=initial,dt=self.dt,horizon=self.steps,offline_required=True,
                           root=(0,0,0),grid=self.grid)
        return graph
