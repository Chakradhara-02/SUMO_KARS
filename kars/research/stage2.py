"""Paper-informed Stage 2 scenarios; explicit geometry/stand-in reconstructions.

Defaults are fixed before observing behavior. This is qualitative validation,
not the independent multi-trial comparison campaign in Stages 4-6.
"""
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from kars.models import ROOT
from kars.sumo_setup import binary


def prepare_stage2_network(folder,lanes=3,width=3.2):
    if lanes==3 and width==3.2:return ROOT/'sumo/network/road.net.xml'
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    edges=ET.parse(ROOT/'sumo/network/edges.edg.xml')
    for edge in edges.getroot():
        if edge.get('id') in ('in','out'):edge.set('numLanes',str(lanes));edge.set('width',str(width))
    edge_file=folder/'paper.edges.xml';edges.write(edge_file)
    net=folder/'paper.net.xml'
    subprocess.run([binary('netconvert'),'--node-files',str(ROOT/'sumo/network/nodes.nod.xml'),
        '--edge-files',str(edge_file),'--output-file',str(net),'--offset.disable-normalization','true',
        '--no-turnarounds','true'],check=True,capture_output=True,text=True)
    return net


def paper_construction_areas(origin_x=100.,origin_y=-9.):
    # Fig. 9 specifies these two 6x6 areas; this is NOT Table I's ambiguous
    # small/medium/large comparison. Coordinates are rigidly translated.
    return [{'name':name,'center':(origin_x+x,origin_y+y),'length':6.,'width':6.}
        for name,x,y in [('work_truck',30.,1.5),('temporary_barrier',78.,-4.5)]]


def add_construction_actors(tree,areas,lanes,width):
    root=tree.getroot()
    names={area['name'] for area in areas};types={name+'_paper_type' for name in names}
    # Synthetic legacy route templates already contain these placeholder IDs.
    # Replace only those actors with the declared geometry, never add a second.
    for existing in list(root):
        if (existing.tag=='vehicle' and existing.get('id') in names) or (existing.tag=='vType' and existing.get('id') in types):
            root.remove(existing)
    for area in areas:
        name=area['name'];x,y=area['center'];type_id=name+'_paper_type'
        root.insert(0,ET.Element('vType',id=type_id,length=str(area['length']),width=str(area['width']),
            maxSpeed='1',accel='1',decel='4',sigma='0',guiShape='truck'))
        lane=round((y+lanes*width)/width-.5)
        vehicle=ET.SubElement(root,'vehicle',id=name,type=type_id,route='main',depart='0',
            departPos=str(x+area['length']/2),departLane=str(lane),departSpeed='0')
        ET.SubElement(vehicle,'stop',lane=f'in_{lane}',endPos=str(x+area['length']/2),duration='100000')
    moving=[n for n in root if n.tag in ('vehicle','flow')]
    for n in moving:root.remove(n)
    root.extend(sorted(moving,key=lambda n:float(n.get('depart',n.get('begin','0')))))


def stage2_conditions():
    rows=[]
    def add(name,kind,steps,duration,**profile):
        rows.append({'id':name,'seed':1211,'steps':steps,'duration':duration,
            'experiment':{'kind':kind,'paper_scenario':True,**profile}})
    for speed in (80,60,30):add(f'static_{speed}kmh','static_speed',30,20.,cap_mps=speed/3.6)
    add('construction_figure9','construction',30,30.,length=6.,width=6.)
    for kind,delays in [('red_to_green',range(1,7)),('green_to_red',range(1,5)),('lead_braking',range(1,5))]:
        for delay in delays:add(f'{kind}_{delay}s',kind,60,12.,**{('onset_seconds' if kind=='lead_braking' else 'switch_seconds'):delay})
    add('crosswalk_vru','crosswalk_vru',30,18.)
    rows[-1]['pedestrian_standin']={'x':435.,'y_start':-10.5,'vy':1.4,'begin':2.,'finish':10.,'size':.6}
    return rows


def pedestrian_state(config,now):
    spec=config.get('pedestrian_standin')
    if not spec or not spec['begin']<=now<spec['finish']:return None
    return {'x':spec['x'],'y':spec['y_start']+spec['vy']*(now-spec['begin']),
            'vx':0.,'vy':spec['vy'],'size':spec['size'],'active':(spec['begin'],spec['finish'])}
