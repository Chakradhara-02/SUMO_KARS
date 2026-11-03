"""Strict, provenance-preserving NGSIM CSV ingestion and local scene extraction.

Source schema/units: FHWA dataset 8ect-6jqj. Distances are feet, velocities
feet/s, accelerations feet/s². Global_Time increments are milliseconds, but
the supplied Peachtree records do not have trustworthy epoch-date magnitude.
Use relative time; never multiply an entire timestamp column by 1000 blindly.
"""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

SOURCE_URL='https://catalog.data.gov/dataset/next-generation-simulation-ngsim-vehicle-trajectories-and-supporting-data'
COLUMNS_URL='https://data.transportation.gov/api/views/8ect-6jqj/columns.json'
FEET_TO_METRES=.3048
REQUIRED=['vehicle_id','frame_id','global_time','global_x','global_y','local_x','local_y',
          'v_length','v_width','v_class','v_vel','v_acc','lane_id','location']
KEY=['location','frame_time_origin_ms','vehicle_id','frame_id']


def file_sha256(path):
    value=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda:stream.read(1024*1024),b''):value.update(part)
    return value.hexdigest()


@dataclass
class NGSIMData:
    data: object
    quarantine: object
    raw_rows: int
    exact_duplicates: int
    source: str
    sha256: str
    selection_scope: dict | None = None

    def profile(self):
        d=self.data
        sessions=d.groupby(['location','frame_time_origin_ms']).agg(
            rows=('vehicle_id','size'),vehicles=('vehicle_id','nunique'),
            first_time=('global_time','min'),last_time=('global_time','max')).reset_index().to_dict('records')
        conflict=d.duplicated(KEY,keep=False)
        return {'source':self.source,'source_sha256':self.sha256,'source_url':SOURCE_URL,'selection_scope':self.selection_scope,
            'raw_rows':self.raw_rows,'valid_unique_rows':len(d),'quarantined_rows':len(self.quarantine),
            'exact_duplicate_rows_removed':self.exact_duplicates,'conflicting_key_rows':int(conflict.sum()),
            'key':KEY,'locations':d.location.value_counts().to_dict(),'sessions':sessions,
            'missing_optional_fields':{c:int(d[c].isna().sum()) for c in ['section_id','direction','movement'] if c in d},
            'invalid_lane_codes_for_straight_scene':int((~d.lane_id.between(1,6)).sum()),
            'peachtree_epoch_date_trusted':False,'time_use':'relative milliseconds within explicit frame/time-origin group',
            'units':{'position':'feet','speed':'feet/second','acceleration':'feet/second^2','relative_time':'milliseconds'},
            'note':'Frame/time origins separate collection timelines; they are derived labels, not author subset identifiers.'}


def load_ngsim(path,chunksize=100000,window_filter=None):
    path=Path(path);parts=[];bad=[];raw_rows=0;source_rows=0
    for chunk in pd.read_csv(path,dtype='string',keep_default_na=False,chunksize=chunksize,encoding='utf-8-sig'):
        chunk.columns=[c.strip().lower() for c in chunk.columns]
        missing=set(REQUIRED)-set(chunk.columns)
        if missing:raise ValueError('Missing NGSIM columns: '+str(sorted(missing)))
        chunk['source_record']=np.arange(source_rows+2,source_rows+len(chunk)+2);source_rows+=len(chunk)
        chunk['location']=chunk.location.str.strip().str.lower()
        if window_filter is not None:
            f=window_filter
            frame=pd.to_numeric(chunk.frame_id.str.replace(',','',regex=False),errors='coerce')
            timestamp=pd.to_numeric(chunk.global_time.str.replace(',','',regex=False),errors='coerce')
            selected=(chunk.location==f['location'])&frame.between(f['start_frame'],f['start_frame']+f['frames']-1)
            selected &= timestamp-100*frame==f['origin']
            chunk=chunk.loc[selected].copy()
        raw_rows+=len(chunk)
        if chunk.empty:continue
        for column in [c for c in chunk if c not in ('location','source_record')]:
            chunk[column]=pd.to_numeric(chunk[column].str.replace(',','',regex=False),errors='coerce')
        numeric=[c for c in REQUIRED if c!='location']
        valid=chunk[numeric].notna().all(axis=1)&np.isfinite(chunk[numeric].astype(float)).all(axis=1)
        valid &= (chunk.location!='')&(chunk.v_length>0)&(chunk.v_width>0)&(chunk.v_vel>=0)
        for c in ['vehicle_id','frame_id','global_time','lane_id','v_class']:
            valid &= (chunk[c]>=0)&(chunk[c]%1==0)
        rejected=chunk.loc[~valid].copy();rejected['reason']='Missing/nonfinite/invalid required trajectory values'
        bad.append(rejected);clean=chunk.loc[valid].copy()
        for c in ['vehicle_id','frame_id','global_time','lane_id','v_class']:clean[c]=clean[c].astype('int64')
        clean['frame_time_origin_ms']=clean.global_time-100*clean.frame_id
        parts.append(clean)
    if not parts:raise ValueError('Empty NGSIM file')
    data=pd.concat(parts,ignore_index=True);columns=[c for c in data if c!='source_record']
    duplicates=data.duplicated(columns);count=int(duplicates.sum());data=data.loc[~duplicates].copy()
    return NGSIMData(data,pd.concat(bad,ignore_index=True),raw_rows,count,str(path.resolve()),file_sha256(path),window_filter)


def extract_window(dataset,location,origin,vehicle,start_frame,frames=31,section=None,direction=None):
    if not isinstance(frames,int) or frames<2:raise ValueError('At least two frames required')
    d=dataset.data
    selected=d[(d.location==location)&(d.frame_time_origin_ms==origin)&d.frame_id.between(start_frame,start_frame+frames-1)].copy()
    if section is not None:selected=selected[selected.section_id==section]
    if direction is not None:selected=selected[selected.direction==direction]
    if selected.duplicated(KEY).any():raise ValueError('Conflicting source records in requested window; resolve explicitly')
    ego=selected[selected.vehicle_id==vehicle].sort_values('frame_id')
    if list(ego.frame_id)!=list(range(start_frame,start_frame+frames)):
        raise ValueError('Ego window is incomplete or frame IDs are ambiguous')
    if not np.all(np.diff(ego.global_time)==100):raise ValueError('Window does not have continuous 100 ms timing')
    positions=ego[['global_x','global_y']].to_numpy(float)*FEET_TO_METRES
    displacement=positions[-1]-positions[0];distance=float(np.linalg.norm(displacement))
    if distance<.5:raise ValueError('Road tangent cannot be inferred from a stationary/very short window')
    tangent=displacement/distance;normal=np.array([-tangent[1],tangent[0]])
    relative=(selected[['global_x','global_y']].to_numpy(float)*FEET_TO_METRES-positions[0])
    selected['x_m']=100+relative@tangent;selected['y_m']=relative@normal
    selected['time_s']=(selected.global_time-int(ego.global_time.iloc[0]))/1000
    selected['speed_mps']=selected.v_vel*FEET_TO_METRES
    selected['acceleration_mps2']=selected.v_acc*FEET_TO_METRES
    selected['length_m']=selected.v_length*FEET_TO_METRES;selected['width_m']=selected.v_width*FEET_TO_METRES
    ego_local=selected[selected.vehicle_id==vehicle].sort_values('frame_id')
    # Observed scalar velocity is longitudinal here; transverse velocity comes
    # from the transformed observed positions, with its noise left visible.
    vy=np.gradient(ego_local.y_m.to_numpy(),ego_local.time_s.to_numpy())
    initial=ego_local.iloc[0]
    manifest={'source_url':SOURCE_URL,'source_sha256':dataset.sha256,'source_path':dataset.source,
        'selection':{'location':location,'frame_time_origin_ms':origin,'vehicle_id':vehicle,
                     'start_frame':start_frame,'frames':frames,'section':section,'direction':direction},
        'transform':{'origin_global_metres':positions[0].tolist(),'longitudinal_unit':tangent.tolist(),
                     'lateral_unit':normal.tolist(),'longitudinal_offset_m':100.,'feet_to_metres':FEET_TO_METRES},
        'initial_state':{'x':float(initial.x_m),'vx':float(initial.speed_mps),'y':float(initial.y_m),'vy':float(vy[0]),'time':0.},
        'source_records':selected.source_record.astype(int).tolist(),
        'time_origin_policy':'relative only; raw epoch interpretation not repaired',
        'velocity_policy':'reported longitudinal speed, finite-difference transverse speed; no clipping or hidden smoothing',
        'road_geometry_policy':'local straight tangent inferred from selected trajectory; not the author map',
        'exact_author_subset':False}
    return selected.sort_values(['frame_id','vehicle_id']),manifest


def save_window(data,manifest,folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    data.to_csv(folder/'trajectory_si.csv',index=False)
    (folder/'selection.json').write_text(json.dumps(manifest,indent=2,allow_nan=False))


def initialize_sumo_routes(folder,tree,idm_parameters,*,lanes=3,lane_width=3.2,ego_target_lane=None,
                           longitudinal_offset=0.,network_file=None):
    """Seed the existing three-lane straight SUMO road from a pinned snapshot.

    This is a declared reconstructed-road experiment, not an original NGSIM map
    import and not trajectory replay. Original source vy remains in provenance;
    SUMO initially places vehicles parallel to their lanes and then evolves them.
    """
    import xml.etree.ElementTree as ET
    folder=Path(folder);manifest=json.loads((folder/'selection.json').read_text())
    source=Path(manifest['source_path'])
    if source.exists() and file_sha256(source)!=manifest['source_sha256']:
        raise ValueError('Raw NGSIM source hash changed')
    data=pd.read_csv(folder/'trajectory_si.csv');initial=data[data.time_s==0].copy()
    ego_id=manifest['selection']['vehicle_id'];ego=initial[initial.vehicle_id==ego_id]
    if len(ego)!=1:raise ValueError('NGSIM initial ego snapshot is missing or ambiguous')
    raw_ego_lane=int(ego.lane_id.iloc[0])
    if not 1<=raw_ego_lane<=3:raise ValueError('Three-lane adapter does not support the selected ego lane')
    target_ego_lane=3-raw_ego_lane if ego_target_lane is None else ego_target_lane
    ego_center=-lanes*lane_width+lane_width/2+target_ego_lane*lane_width
    segments=None
    if network_file:
        network=ET.parse(network_file).getroot();segments=[]
        for edge_index,edge_id in enumerate(('in','out')):
            lane=network.find(f"edge[@id='{edge_id}']/lane")
            points=[[float(v) for v in p.split(',')] for p in lane.get('shape').split()]
            segments.append((edge_index,points[0][0],points[-1][0]))
    root=tree.getroot()
    for node in list(root):
        if node.tag in ('vehicle','flow'):root.remove(node)
    included=[];excluded=[]
    for row in initial.sort_values('vehicle_id').itertuples():
        vehicle=int(row.vehicle_id);raw_lane=int(row.lane_id);reason=None
        lane=target_ego_lane+raw_ego_lane-raw_lane
        lane_center=-lanes*lane_width+lane_width/2+lane*lane_width
        lateral=float(row.y_m)+ego_center-lane_center
        x=float(row.x_m)+longitudinal_offset
        segment=next(((i,left,right) for i,left,right in segments if left+float(row.length_m)+2<=x<=right),None) if segments else None
        if not 0<=lane<lanes:reason='unsupported source lane for reconstructed lane mapping'
        elif (segments is not None and segment is None) or (segments is None and not float(row.length_m)+2<=x<=485):reason='source position outside initialization segment or inside junction'
        elif abs(lateral)>(lane_width-float(row.width_m))/2+1e-8:reason='source lateral position does not fit reconstructed lane'
        if reason:
            if vehicle==ego_id:raise ValueError(reason)
            excluded.append({'vehicle_id':vehicle,'reason':reason});continue
        name='ego' if vehicle==ego_id else 'ngsim_'+str(vehicle);type_id='ngsim_type_'+str(vehicle)
        attributes={'id':type_id,'length':str(row.length_m),'width':str(row.width_m),'carFollowModel':'IDM',
            'laneChangeModel':'SL2015','accel':str(idm_parameters['acceleration']),
            'decel':str(idm_parameters['comfortable_braking']),'emergencyDecel':'8',
            'tau':str(idm_parameters['time_headway']),'minGap':str(idm_parameters['minimum_gap']),
            'maxSpeed':str(max(idm_parameters['desired_speed'],float(row.speed_mps))),'sigma':'0'}
        root.insert(0,ET.Element('vType',attributes))
        attributes=dict(id=name,type=type_id,route='main',depart='0',departLane=str(lane),
                      departPos=str(x-segment[1] if segment else x),departPosLat=str(lateral),departSpeed=str(row.speed_mps))
        if segment:attributes['departEdge']=str(segment[0])
        ET.SubElement(root,'vehicle',**attributes)
        included.append({'source_vehicle':vehicle,'sumo_vehicle':name,'x_m':x,'y_m':row.y_m+ego_center,
                         'speed_mps':row.speed_mps,'length_m':row.length_m,'width_m':row.width_m})
    return {'source_sha256':manifest['source_sha256'],'selection':manifest['selection'],
        'included':included,'excluded':excluded,'initial_measured_vy':manifest['initial_state']['vy'],
        'initial_sumo_vy':0.,'raw_hash_verified':source.exists(),
        'mode':f'NGSIM-derived initial conditions; reconstructed {lanes}-lane road; IDM/MOBIL evolution, not replay',
        'exact_author_subset':False,'rigid_longitudinal_translation_m':longitudinal_offset,
        'road_lanes':lanes,'lane_width_m':lane_width,'ego_target_lane':target_ego_lane}
