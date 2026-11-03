"""Explicit matched trial perturbations; never modifies legacy/city execution."""
import numpy as np


def initialize_trial(tree,config,ngsim=None):
    root=tree.getroot();ego=root.find("vehicle[@id='ego']")
    synthetic=config.get('synthetic_ego')
    if synthetic:
        ego.set('departPos',str(synthetic['x']));ego.set('departSpeed',str(synthetic['speed']));ego.set('departLane',str(synthetic['lane']))
        kind=root.find(f"vType[@id='{ego.get('type')}']")
        kind.set('length',str(synthetic['length']));kind.set('width',str(synthetic['width']))
    trial=config.get('trial_initialization')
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
