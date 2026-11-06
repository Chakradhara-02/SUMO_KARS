"""Explicit matched trial perturbations; never modifies legacy/city execution."""
import numpy as np
from copy import deepcopy


def initialize_trial(tree,config,ngsim=None):
    root=tree.getroot();ego=root.find("vehicle[@id='ego']")
    synthetic=config.get('synthetic_ego')
    if synthetic:
        ego.set('departPos',str(synthetic['x']));ego.set('departSpeed',str(synthetic['speed']));ego.set('departLane',str(synthetic['lane']))
        kind=deepcopy(root.find(f"vType[@id='{ego.get('type')}']"));kind.set('id','synthetic_ego_type')
        kind.set('length',str(synthetic['length']));kind.set('width',str(synthetic['width']))
        root.insert(0,kind);ego.set('type','synthetic_ego_type')
    trial=config.get('trial_initialization')
    if config.get('ego_start_speed_mps') is not None:
        ego.set('departSpeed',str(config['ego_start_speed_mps']))
    if config.get('lead_clear_gap_m') is not None:
        lead=root.find("vehicle[@id='lead']")
        if lead is None:raise ValueError('Lead-distance condition requires a lead vehicle')
        vtype=root.find(f"vType[@id='{lead.get('type')}']")
        length=float(vtype.get('length','5'))
        lead.set('departPos',str(float(ego.get('departPos'))+length+config['lead_clear_gap_m']))
    if not trial:return
    rng=np.random.default_rng(trial['background_seed']);changes={}
    for vehicle in root.findall('vehicle'):
        name=vehicle.get('id');speed=vehicle.get('departSpeed','0')
        try:old=float(speed)
        except ValueError:continue
        factor=trial['ego_speed_multiplier'] if name=='ego' else float(rng.uniform(.9,1.1))
        new=old*factor;vehicle.set('departSpeed',str(new));changes[name]={'before_speed':old,'after_speed':new,'factor':factor}
    if ngsim is not None:
        ngsim['trial_initialization']={**trial,'changes':changes}
        for vehicle in ngsim['included']:
            row=changes.get(vehicle['sumo_vehicle'])
            if row:vehicle.update(unperturbed_speed_mps=vehicle['speed_mps'],speed_mps=row['after_speed'])
