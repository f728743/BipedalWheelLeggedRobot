"""Offline screening. No board I/O. Rotor turns, seconds, N m."""
import math
import itertools
from collections import Counter

MM = 2*math.pi*98.665/8
TRAVEL = 2/MM
FOLLOW = .003
def goal(t, duration):
    s = min(1., max(0., t/duration))
    return TRAVEL*s**3*(10+s*(-15+6*s))

def simulate(inertia, static, ratio, duration, period, loss=None, guard=True):
    dt = 1/8000
    x = v = integ = cmd = peak = 0.
    reason = None
    stop = None
    for i in range(round((duration+1.5)/dt)):
        t=i*dt
        if not reason:
            if loss is not None and t>=loss:
                if t>=loss+.2: reason='watchdog'
            elif i%period==0:
                target=goal(t,duration)
                if abs(v)>=.65: reason='speed'
                elif x<=-.0015: reason='reverse'
                elif guard and x>=.003: reason='travel'
                elif max(abs(cmd-x),abs(target-x))>=FOLLOW: reason='tracking'
                elif t>=duration+.4: reason='time'
                else: cmd=target
            if reason: stop=x
        err=30*(cmd-x)-v
        raw=.02*err+integ
        torque=0 if reason else min(.009,max(-.009,raw))
        if abs(raw)<.009: integ+=.2*err*dt
        else: integ*=.99
        if v or abs(torque)>static:
            w=v+(torque-math.copysign(static*ratio,v or torque))/(2*math.pi*inertia)*dt
            v=0 if w*v<0 else w
        x+=v*dt
        peak=max(peak,abs(x))
    return reason,peak*MM,x*MM,abs(x-stop)*MM

if __name__=='__main__':
    for guard,duration,loss in [(True,3,None),(False,3,None),(False,6,None),(True,3,.6),(True,3,.8)]:
        results=[simulate(j,s,r,duration,p,loss,guard) for j,s,r,p in itertools.product(
            (5e-5,2e-4,5e-4),(.002,.006,.010),(.25,.75),(112,320))]
        print(guard,duration,loss,Counter(v[0] for v in results),
              'peak/final/coast ranges mm',[(round(min(x),4),round(max(x),4)) for x in list(zip(*results))[1:]])
    print('target',TRAVEL*360,'guard mm',FOLLOW*MM)
