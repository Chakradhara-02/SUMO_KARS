'Measured road-axis comfort statistics; imported by native and comparison commands.\n\nCommand: python tools/reports/axis_metrics.py'
import numpy as np

def road_axis_metrics(speed,heading,timestamps):
    t=np.asarray(timestamps,dtype=float);vx=np.asarray(speed,dtype=float)*np.sin(np.deg2rad(heading))
    dt=np.diff(t)
    if len(t)<2 or not np.all(dt>0):return {'acceleration_rms':None,'max_jerk':None}
    ax=np.diff(vx)/dt;mid=(t[1:]+t[:-1])/2
    jerk=np.diff(ax)/np.diff(mid)
    return {'acceleration_rms':float(np.sqrt(np.mean(ax**2))),
            'max_jerk':float(np.max(np.abs(jerk))) if len(jerk) else None}
