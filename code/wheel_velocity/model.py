"""Offline PI velocity model. Speeds in rotor turns/s, torques in Nm."""
import csv
from math import pi, cos, copysign
from itertools import product
from pathlib import Path

OUT = Path(__file__).resolve().parent
HZ = 8000
RPM = 60/8
MM = pi*197.33/8
KP = .02
CAP = .012
GAINS = (0, .05, .1, .2, .4)
BASE = (.0002, .008, .0025)


def tick(v, integral, ref, ki, plant, dt, idle=False):
    inertia, static, sliding = plant
    err = ref-v
    torque = KP*err + integral
    if idle:
        torque = integral = 0.
    elif abs(torque) > CAP:
        torque = copysign(CAP, torque)
        integral *= .99
    else:
        integral += ki*err*dt
    if v == 0 and abs(torque) <= static:
        return 0., integral
    accel = (torque-copysign(sliding, v or torque))/(2*pi*inertia)
    new = v+accel*dt
    return (0. if new*v < 0 else new), integral


def profile(rpm, hz):
    ramp = 1 if rpm == 1 else .4
    return [rpm/RPM*(.5-.5*cos(pi*max(0,min(1,t/ramp,(3-t)/ramp))))
            for t in (i/hz for i in range(4*hz))]


def simulate(refs, ki, plant=BASE, hz=HZ, v=0., integral=0., idle=False):
    x = planned = 0.
    dt = 1/hz
    for i, ref in enumerate(refs):
        prev = v
        v, integral = tick(v, integral, ref, ki, plant, dt, idle)
        x += (v+prev)*dt/2
        planned += ref*dt
        yield (i+1)*dt, v, integral, x, planned-x


def run(rpm, ki, plant, refs, hz=HZ):
    start = guard = None
    peak = reverse = after = moving = 0.
    for t,v,s,x,e in simulate(refs, ki, plant, hz):
        if start is None and v:
            start = t
        if guard is None and abs(e) >= .04:
            guard = t
        peak = max(peak,v)
        if 1 < t <= 2 and v:
            moving += 1
        if t == 3:
            at_zero = x
        if t > 3:
            reverse = min(reverse,v)
            after += abs(x-prev_x)
        prev_x = x
    return dict(rpm=rpm,ki=ki,J=plant[0],static=plant[1],sliding=plant[2],
                start_s=start,tracking_threshold_s=guard,peak_rpm=peak*RPM,
                moving_fraction_1_2s=moving/hz,after_zero_path_mm=after*MM,
                after_zero_net_mm=(x-at_zero)*MM,min_after_zero_rpm=reverse*RPM,
                final_I_mNm=s*1000)


def stop(rpm, ki, mode, plant=BASE, hz=HZ):
    # All PI runs begin at steady positive speed with friction compensated.
    initial = {'PI':plant[2], 'loaded':.006, 'zero':0., 'P':0., 'IDLE':0.}[mode]
    peak = last = reverse = 0.
    for t,v,s,x,e in simulate([0.]*hz,ki,plant,hz,rpm/RPM,initial,mode=='IDLE'):
        peak = max(peak,x)
        reverse = min(reverse,v)
        if v:
            last = t
    return dict(rpm=rpm,ki=ki,mode=mode,initial_I_mNm=initial*1000,
                max_forward_mm=peak*MM,net_mm=x*MM,min_rpm=reverse*RPM,
                last_moving_ms=last*1000,final_I_mNm=s*1000)


def save(name, rows):
    with (OUT/name).open('w',newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k:round(v,7) if isinstance(v,float) else v for k,v in row.items()})


if __name__ == '__main__':
    plants = [BASE]+[(j,f,f*k) for j,f,k in product((.00005,.0002,.0005),
                                                    (.002,.006,.010),(.25,.75))]
    runs, stops = [], []
    for rpm in (1,2):
        refs = profile(rpm,HZ)
        for ki in GAINS:
            runs.extend(run(rpm,ki,p,refs) for p in plants)
        stops.extend(stop(rpm,0,m) for m in ('IDLE','P'))
        stops.extend(stop(rpm,k,'PI') for k in GAINS[1:])
        stops.extend(stop(rpm,.2,m) for m in ('zero','loaded'))
    save('profiles.csv',runs)
    save('stop.csv',stops)
