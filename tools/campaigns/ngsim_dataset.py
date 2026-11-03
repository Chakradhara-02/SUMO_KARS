'Tool: ngsim dataset.\n\nCommand: python tools/campaigns/ngsim_dataset.py'
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from kars.research.ngsim import load_ngsim,extract_window,save_window

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('csv',type=Path);p.add_argument('--output',type=Path,default=Path('outputs/ngsim'))
    p.add_argument('--location');p.add_argument('--origin',type=int);p.add_argument('--vehicle',type=int)
    p.add_argument('--start-frame',type=int);p.add_argument('--frames',type=int,default=31)
    p.add_argument('--section',type=int);p.add_argument('--direction',type=int);a=p.parse_args()
    selector={'location':a.location,'origin':a.origin,'start_frame':a.start_frame,'frames':a.frames} if a.vehicle is not None else None
    dataset=load_ngsim(a.csv,window_filter=selector);a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'profile.json').write_text(json.dumps(dataset.profile(),indent=2,allow_nan=False))
    dataset.quarantine.to_csv(a.output/'quarantine.csv',index=False)
    if a.vehicle is not None:
        if a.location is None or a.origin is None or a.start_frame is None:p.error('Window extraction requires location, origin and start-frame')
        data,manifest=extract_window(dataset,a.location,a.origin,a.vehicle,a.start_frame,a.frames,a.section,a.direction)
        save_window(data,manifest,a.output/'selected_window')
    print(a.output/'profile.json')
