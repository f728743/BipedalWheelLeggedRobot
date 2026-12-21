"""Offline only. Run in code/drive_audit."""
import csv
import json
from pathlib import Path
import numpy as np

ROOT = Path('../..')
DOCS = ROOT/'docs'
SNAP = json.loads((ROOT/'code/wheel_sync/coast-185845/before.json').read_text())
HZ = 8000
CPR = SNAP['axis0.encoder.config.cpr']
BW = SNAP['axis0.encoder.config.bandwidth']
Q = BW**2/HZ/CPR
KT = SNAP['axis0.motor.config.torque_constant']
KP = SNAP['axis0.controller.config.vel_gain']
R = SNAP['axis0.motor.config.phase_resistance']
L = SNAP['axis0.motor.config.phase_inductance']


def save(name,rows):
    with open(name+'.csv','w') as f:
        out = csv.DictWriter(f, fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k:round(v,9) if isinstance(v,float) else v for k,v in row.items()})


def holds():
    for label in ('zero','control'):
        with (DOCS/f'wheel-ki-{label}/Run.jsonl').open() as f:
            a = [r for r in map(json.loads,f) if r.get('phase')=='hold']
        t,v,ref,iq,pos = np.array([[r[k] for k in ('t','vel','ref','iq','pos')] for r in a]).T
        yield dict(series=label,n=len(v),interval_ms=1000*np.median(np.diff(t)),
                   span_deg=360*np.ptp(pos),vel_std=np.std(v),vel_max=max(abs(v)),
                   nonzero_pct=100*np.mean(v!=0),grid_error=max(abs(v/Q-np.rint(v/Q))),
                   p_equiv_A=np.std(v)*KP/KT,ref_std_A=np.std(ref),iq_std_A=np.std(iq))


def clipped():
    for name,file in [('Break','break250.csv'),('Single',DOCS/'wheel-repeat/Single.csv')]:
        with open(file) as f:
            for r in csv.DictReader(f):
                u,ref = float(r['input_torque']),float(r['iq_ref'])
                if u>0 and ref < u/KT-1e-4:
                    # Inverse of the upper branch of limitVel, conditional on clipping.
                    v = .8-ref*KT/KP
                    step = round(v/Q)
                    yield dict(trial=name,t=float(r['t']),command_A=u/KT,reference_A=ref,
                               sampled_vel=float(r['vel']),inferred_vel=v,steps=step,
                               reconstructed_A=(.8-step*Q)*KP/KT)


def current(bandwidth):
    # Ideal RL with zero order hold, no voltage saturation or back EMF.
    decay = np.exp(-R/L/HZ)
    i = integral = 0.
    trace = []
    for _ in range(160):
        err = .1-i
        voltage = integral + bandwidth*L*err
        integral += bandwidth*R*err/HZ
        i = decay*i+(1-decay)*voltage/R
        trace.append(i)
    return np.array(trace)


if __name__ == '__main__':
    save('hold',list(holds()))
    save('limit',list(clipped()))
    rows = []
    for b in (500,1000,1500):
        i = current(b)
        rows.append(dict(rad_s=b,kp=L*b,ki=R*b,t90_ms=(np.argmax(i>=.09)+1)*1000/HZ,
                         peak_A=max(i),final_A=i[-1]))
    save('current',rows)
