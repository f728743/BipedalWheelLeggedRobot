"""Offline investigation of the last control trial. No device interface."""
import csv
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
ROOT = AUDIT.parents[1]
CONFIG = json.loads((AUDIT/'hold-control/before.json').read_text())
MOTOR = {k.split('.')[-1]:v for k,v in CONFIG.items() if k.startswith('axis0.motor.config.')}
R, L = MOTOR['phase_resistance'], MOTOR['phase_inductance']
B = MOTOR['current_control_bandwidth']
DT = 1/8000
MAX_REF = min(.6, .012/MOTOR['torque_constant'])
FILES = {
    'Ki0-am':'docs/wheel-ki-zero/Run.jsonl',
    'Ki20-am':'docs/wheel-ki-control/Run.jsonl',
    'charged':'docs/wheel-startup/USB-20261221-112559.jsonl',
    'startup':'docs/wheel-startup/USB-20261221-113124.jsonl',
    'sync1':'code/wheel_sync/sync-20261221-115129.jsonl',
    'sync2':'code/wheel_sync/sync-20261221-184424.jsonl',
    'position':'code/wheel_sync/position-185029/trial.jsonl',
    'coast':'code/wheel_sync/coast-185845/trial.jsonl',
    'swing1':'code/drive_audit/20261221-194911/samples.jsonl',
    'swing2':'code/drive_audit/20261221-195316/samples.jsonl',
    'Ki0-pm':'code/drive_audit/hold-zero/run.jsonl',
    'Ki20-pm':'code/drive_audit/hold-control/run.jsonl',
}


def save(name, rows):
    with (HERE/name).open('w') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k:round(float(v),9) if isinstance(v,(float,np.floating)) else v
                          for k,v in row.items()})


def samples(name):
    with (ROOT/FILES[name]).open() as f:
        rows = [r for r in map(json.loads,f) if r.get('state')==8 and 'iq' in r
                and r.get('phase','hold') in ('hold','active')]
    assert all(not any(r['errors']) for r in rows)
    return np.array([[r[k] for k in ('t','iq','ref','vel','pos','vbus')] for r in rows])


def logs():
    summary, events = [], []
    for name,file in FILES.items():
        t,iq,ref,v,x,bus = samples(name).T
        dt = np.diff(t)
        t -= t[0]
        assert min(dt)>0
        summary.append(dict(series=name,file=file,n=len(t),median_ms=1000*np.median(dt),
                            p99_abs_iq=np.percentile(abs(iq),99),peak_abs_iq=max(abs(iq)),
                            peak_abs_ref=max(abs(ref)),above_300=int(sum(abs(iq)>.3)),
                            above_600=int(sum(abs(iq)>.6)),abs_gap_max=max(abs(iq-ref))))
        for j in np.flatnonzero(abs(iq)>.3):
            events.append(dict(series=name,index=int(j),t_s=t[j],iq_A=iq[j],ref_A=ref[j],
                               prev_A=iq[j-1] if j else '',next_A=iq[j+1] if j+1<len(iq) else '',
                               vel=v[j],rotor_turn=x[j],bus_V=bus[j]))
    return summary,events


def response(ref, delay, resistance=R, inductance=L):
    """RL and PI from zero, ZOH delayed by delay samples, including fractions."""
    whole = int(delay)
    frac = delay-whole
    a = np.exp(-DT*resistance/inductance)
    b = np.exp(-(1-frac)*DT*resistance/inductance)
    volt = np.zeros(len(ref)+whole+1)
    i = integral = 0.
    out = []
    for k,target in enumerate(ref):
        error = target-i
        volt[k+whole+1] = integral+B*L*error
        integral += B*R*DT*error
        i = a*i+((b-a)*volt[k]+(1-b)*volt[k+1])/resistance
        out.append(i)
    return np.array(out)


def bounds():
    for delay in (0,1,1.5,2,3):
        for scale_r,scale_l in ((1,1),(.8,1),(1.2,1),(1,.8),(1,1.2)):
            h = response(np.r_[1.,np.zeros(799)], delay, R*scale_r, L*scale_l)
            assert max(abs(h[-80:]))<1e-14
            # Measurement noise enters the PI with the opposite sign.
            # Reported current = h*ref + (delta - h)*noise, h starts one tick later.
            gain = np.sum(abs(h))
            combined = MAX_REF*gain + (1+gain)*adc(.0005)['max_with_offset_rounding_A']
            yield dict(combined_A=combined,delay_ticks=delay,R_scale=scale_r,L_scale=scale_l,
                       step_peak_A=MAX_REF*max(h.cumsum()),
                       max_100ms_A=MAX_REF*sum(abs(h)),tail=max(abs(h[-80:])))


def adc(shunt):
    requested = .9*1.35/(shunt*MOTOR['requested_current_range'])
    gain = max([g for g in (10,20,40,80) if g<=requested],default=10)
    lsb = 3.3/4096/gain/shunt
    return dict(shunt_uOhm=shunt*1e6,gain=gain,phase_lsb_A=lsb,
                max_rounding_q_A=lsb,max_with_offset_rounding_A=2*lsb)


if __name__ == '__main__':
    summary,events = logs()
    save('logs.csv',summary)
    save('events.csv',events)
    save('bounds.csv',list(bounds()))
    save('adc.csv',[adc(x) for x in (.0005,.000675)])
    print(sum(r['n'] for r in summary),len(events))
