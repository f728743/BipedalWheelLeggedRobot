"""Offline rotor displacement. Angles in degrees, input torque in mNm."""
import csv
from pathlib import Path
import numpy as np

DOCS = Path(__file__).resolve().parents[3] / 'docs'


def read(path):
    return np.genfromtxt(path, delimiter=',', names=True, dtype=None, encoding='utf8')


def trials():
    a = read('break.csv')
    rest = a[a['phase']=='zero']
    for ma in range(50,251,25):
        pulse = a[a['phase']==f'pulse{ma}']
        after = a[a['phase']==f'rest{ma}']
        yield str(ma), rest, pulse, after
        rest = after
    for kind in ('torque','velocity'):
        a = read(DOCS/f'wheel-vt/VT-{kind}.csv')
        yield kind, *(a[a['phase']==k] for k in ('zero','pulse','release'))


def window(a, start, end):
    t = (a['t']-a['t'][0])*1000
    return a[(t >= start) & (t < end)]


def rest_delta(before, n):
    # Compare neighbouring means in the last 20 samples before each command.
    p = before['pos'][-20:]*360
    return max(abs(p[i-n:i].mean()-p[i:i+8].mean()) for i in range(n,len(p)-7))


def measure(trial, load=(60,110), release=(60,170), n=10):
    key, before, pulse, after = trial
    pre = before['pos'][-n:]*360
    origin = pre.mean()
    active = window(pulse,*load)
    settled = window(after,*release)
    shift = lambda a: a['pos'].mean()*360-origin
    on = shift(active) if len(active) else np.nan
    off = shift(settled)
    return dict(trial=key, torque_mNm=1000*pulse['input_torque'].mean(),
                duration_ms=1000*(after['t'][0]-pulse['t'][0]), pre_deg=origin,
                span_deg=np.ptp(pre), rest10_8=rest_delta(before,10), rest4_8=rest_delta(before,4), n_on=len(active), n_off=len(settled),
                iq_ref_A=active['iq_ref'].mean() if len(active) else np.nan,
                iq_A=active['iq'].mean() if len(active) else np.nan,
                on_deg=on, off_deg=off, return_deg=on-off if key != "velocity" else np.nan,
                peak_deg=max(pulse['pos'].max(),after['pos'].max())*360-origin,
                tail_deg=shift(after[-n:]), tail_span_deg=np.ptp(after['pos'][-n:])*360)


def slope(x,y):
    return x@y/(x@x)


def stats(rows):
    x = np.array([r['torque_mNm'] for r in rows])
    out = {}
    for key in ('on_deg','return_deg'):
        y = np.array([r[key] for r in rows])
        c = slope(x,y)
        loo = np.array([slope(np.delete(x,i),np.delete(y,i)) for i in range(len(x))])
        out[key] = (c, np.sqrt(np.mean((x*c-y)**2)), np.sqrt(np.mean((x*loo-y)**2)),
                    loo.min(),loo.max())
    return out


def velocity(pulse, after, compliance):
    # K*x = Kp*(ref-x') + Ki*(integral(ref)-x), x in rotor turns.
    k = 360/(1000*compliance)
    x = planned = 0.
    ts = np.r_[pulse['t'],after['t']]
    refs = np.r_[pulse['input_vel'],after['input_vel']]
    result = [0.]
    for dt,ref in zip(np.diff(ts),refs):
        # Exact solution with affine forcing during each held command.
        rate = (k+.2)/.02
        b = .2*ref/(k+.2)
        a = (.02*ref+.2*planned-.02*b)/(k+.2)
        x = a+b*dt+(x-a)*np.exp(-rate*dt)
        planned += dt*ref
        result.append(x*360)
    return np.array(result)


def save(path,rows):
    with open(path,'w') as f:
        out = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k:round(v,7) if isinstance(v,float) else v for k,v in row.items()})


def run():
    data = list(trials())
    rows = [measure(t) for t in data]
    save('summary.csv',rows)
    checks = []
    for load, release, n in [((60,110),(60,170),10), ((35,90),(60,170),10),
                             ((60,110),(90,175),10), ((60,110),(60,170),6)]:
        r = [measure(t,load,release,n) for t in data]
        for metric,(c,rmse,loo,low,high) in stats(r[:8]).items():
            checks.append(dict(load=str(load),release=str(release),n=n,metric=metric,
                               slope=c,rmse_deg=rmse,loo_deg=loo,min_slope=low,max_slope=high,
                               vt_pred_deg=c*4,vt_meas_deg=r[9][metric]))
    save('checks.csv',checks)
    _,before,pulse,after = data[-1]
    pred = velocity(pulse,after,checks[0]['slope'])
    obs = 360*(np.r_[pulse['pos'],after['pos']]-before['pos'][-10:].mean())
    t = 1000*(np.r_[pulse['t'],after['t']]-pulse['t'][0])
    save('velocity.csv',[dict(ms=u,observed_deg=v,predicted_deg=w) for u,v,w in zip(t,obs,pred)])
    print('VT velocity, end pulse and last ten after',obs[len(pulse)-1],pred[len(pulse)-1],
          obs[-10:].mean(),pred[-10:].mean())
    return data, rows, checks, (t,obs,pred)


if __name__ == '__main__':
    run()
