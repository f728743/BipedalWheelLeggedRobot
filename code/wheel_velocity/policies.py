"""Offline-only comparison of integral control policies."""
from itertools import product
from math import exp
from model import BASE, HZ, RPM, MM, KP, CAP, tick, profile, save

POLICIES = ('PI','cap4','cap6','cap8','reset','fade10','fade50','fade150','late50')
PLANTS = [BASE]+[(j,f,f*k) for j,f,k in product((.00005,.0002,.0005),
                                                (.002,.006,.010),(.25,.75))]


def compare(rpm, policy, plant=BASE, case='ramp', hz=HZ, trace=None):
    ramp = case == 'ramp'
    refs = profile(rpm,hz) if ramp else [0.]*hz
    v = 0. if ramp else rpm/RPM
    integral = {'ramp':0., 'steady':plant[2], 'loaded':.006}[case]
    limit = int(policy[3:])/1000 if policy.startswith('cap') else None
    decay = exp(-1000/(hz*int(policy[4:]))) if policy.startswith(('fade','late')) else 1.
    zero = 3*hz if ramp else 0
    brake = zero - (round((1 if rpm==1 else .4)*hz) if ramp else 0)
    fade_start = zero if policy.startswith("late") else brake
    start = None
    peak = v
    x = planned = err = path = back = jump = last = 0.
    prior = min(limit or CAP, integral)
    dt = 1/hz
    for i,ref in enumerate(refs):
        if i == brake:
            x0, p0 = x, planned
        if limit:
            integral = min(limit,max(-limit,integral))
        if i == zero and policy == 'reset':
            integral = 0.
        if i >= fade_start:
            integral *= decay
        torque = min(CAP,max(-CAP,KP*(ref-v)+integral))
        if i == zero:
            # For step tests the preceding reference equals initial speed.
            jump = abs(torque - prior)
        prior = torque
        old = v
        v,integral = tick(old,integral,ref,.2,plant,dt)
        dx = (old+v)*dt/2
        x += dx
        planned += ref*dt
        if i < brake:
            err = max(err,abs(planned-x))
        if i >= brake:
            back += max(0.,-dx)
        if i >= zero:
            path += abs(dx)
            if dx:
                last = (i-zero+1)*dt
        if start is None and v:
            start = (i+1)*dt
        peak = max(peak,v)
        if trace is not None:
            trace.append(((i+1)*dt,v*RPM,x*MM,torque*1000))
    return dict(case=case,rpm=rpm,policy=policy,J=plant[0],static=plant[1],
                sliding=plant[2],start_ms=start*1000 if ramp and start else None,
                peak_rpm=peak*RPM,guard=int(err>=.04),
                brake_error_mm=((x-x0)-(planned-p0))*MM,
                after_zero_mm=path*MM,back_mm=back*MM,zero_jump_mNm=jump*1000,
                last_move_ms=last*1000)


if __name__ == '__main__':
    save('policies.csv',[compare(r,p,m,c) for c,r,m,p in product(
        ('ramp','steady','loaded'),(1,2),PLANTS,POLICIES)])
