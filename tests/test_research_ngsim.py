import pandas as pd
import pytest
from kars.research.ngsim import load_ngsim,extract_window,FEET_TO_METRES
from kars.research.ngsim import save_window,initialize_sumo_routes
from kars.research.sumo import settings
import xml.etree.ElementTree as ET


def rows():
    return [dict(Vehicle_ID=7,Frame_ID=i+1,Global_Time=1000+i*100,Local_X=1,Local_Y=10+i*4,
        Global_X=100,Global_Y=1000+i*4,v_length=15,v_Width=6,v_Class=2,v_Vel=40,v_Acc=0,Lane_ID=1,
        Location='peachtree',Section_ID=1,Direction=2,Movement=1,Total_Frames='1,156') for i in range(4)]


def test_numeric_thousands_feet_units_relative_time_and_provenance(tmp_path):
    path=tmp_path/'data.csv';pd.DataFrame(rows()).to_csv(path,index=False);dataset=load_ngsim(path,chunksize=2)
    assert dataset.data.total_frames.iloc[0]==1156
    data,manifest=extract_window(dataset,'peachtree',900,7,1,4,1,2)
    assert data.speed_mps.iloc[0]==pytest.approx(40*FEET_TO_METRES)
    assert data.x_m.iloc[-1]-data.x_m.iloc[0]==pytest.approx(12*FEET_TO_METRES)
    assert data.time_s.iloc[-1]==pytest.approx(.3)
    assert len(manifest['source_records'])==4 and len(manifest['source_sha256'])==64
    assert not manifest['exact_author_subset']


def test_exact_duplicates_are_counted_but_conflicts_never_silently_deduplicated(tmp_path):
    values=rows();values.append(values[0].copy());path=tmp_path/'data.csv';pd.DataFrame(values).to_csv(path,index=False)
    dataset=load_ngsim(path);assert dataset.exact_duplicates==1 and len(dataset.data)==4
    values[-1]['v_Vel']=41;pd.DataFrame(values).to_csv(path,index=False);dataset=load_ngsim(path)
    assert dataset.profile()['conflicting_key_rows']==2
    with pytest.raises(ValueError,match='Conflicting'):extract_window(dataset,'peachtree',900,7,1,4)


def test_invalid_records_are_quarantined_and_missing_ego_frames_fail(tmp_path):
    values=rows();values[1]['v_length']=-1;path=tmp_path/'data.csv';pd.DataFrame(values).to_csv(path,index=False)
    dataset=load_ngsim(path);assert len(dataset.quarantine)==1
    with pytest.raises(ValueError,match='incomplete'):extract_window(dataset,'peachtree',900,7,1,4)


def test_reused_vehicle_ids_do_not_merge_different_collection_origins(tmp_path):
    first=rows();second=[{**r,'Global_Time':r['Global_Time']+100000} for r in rows()]
    path=tmp_path/'data.csv';pd.DataFrame(first+second).to_csv(path,index=False);dataset=load_ngsim(path)
    assert dataset.data.frame_time_origin_ms.nunique()==2
    assert len(extract_window(dataset,'peachtree',900,7,1,4)[0])==4


def test_sumo_initialization_preserves_source_dimensions_speed_and_pins_provenance(tmp_path):
    path=tmp_path/'data.csv';pd.DataFrame(rows()).to_csv(path,index=False);dataset=load_ngsim(path)
    data,manifest=extract_window(dataset,'peachtree',900,7,1,4)
    save_window(data,manifest,tmp_path/'scene')
    tree=ET.ElementTree(ET.fromstring('<routes><route id="main" edges="in out"/></routes>'))
    result=initialize_sumo_routes(tmp_path/'scene',tree,settings()['idm'])
    vehicle=tree.getroot().find('vehicle');vtype=tree.getroot().find('vType')
    assert vehicle.get('id')=='ego'
    assert float(vehicle.get('departSpeed'))==pytest.approx(40*.3048)
    assert float(vtype.get('length'))==pytest.approx(15*.3048)
    assert vtype.get('carFollowModel')=='IDM' and result['raw_hash_verified']
    assert not result['exact_author_subset']
