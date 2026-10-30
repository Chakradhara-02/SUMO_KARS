"""Unnumbered evaluation expressions, kept distinct from Eq. 29-31 costs."""
import numpy as np


def sample_metrics(speed,acceleration,timestamps):
    v,a,t=(np.asarray(value,dtype=float) for value in (speed,acceleration,timestamps))
    if v.ndim!=1 or v.shape!=a.shape or v.shape!=t.shape or not len(v) or not np.all(np.isfinite([v,a,t])):
        raise ValueError('Nonempty equal-length finite measured vectors required')
    if np.any(np.diff(t)<=0):raise ValueError('Strictly increasing observation times required')
    jerk=np.diff(a)/np.diff(t)
    return {'average_speed':float(np.mean(v)),'acceleration_rms':float(np.sqrt(np.mean(a**2))),
            'max_jerk':float(np.max(np.abs(jerk))) if len(jerk) else 0.}


def success_rate(flags):
    values=list(flags)
    if any(v not in (False,True,0,1) for v in values):raise ValueError('Binary success flags required')
    return 100.*sum(values)/len(values) if values else None


def aggregate_runs(results):
    # Blocked baseline conditions are not trials and must not enter a divisor.
    measured=[r['metrics'] for r in results if 'metrics' in r]
    return {'measured_trials':len(measured),
            'collision_free_arrival_rate_percent':success_rate(m['success'] for m in measured),
            'compliant_success_rate_percent':success_rate(m['compliant_success'] for m in measured),
            'note':'Duration-limited non-arrivals count as unsuccessful; empty/blocked-only denominator is undefined, not zero.'}
