"""Sensitivity only. Rigid transmission, no noise."""
import csv
from itertools import product
import numpy as np
from fit import HZ, inputs, step
from report import parameters


def compare(hz):
    trials = inputs()
    lo = min(a['pos'].min() for a in trials.values())
    hi = max(a['pos'].max() for a in trials.values())
    variants = list(product([0,2,3,4], trials, [0,1,10]))
    origins = np.array([trials[name]['pos'][0] for _,name,_ in variants])
    params = parameters()[[i for i,_,_ in variants]].T
    decay = np.array([np.exp(-1000/(HZ*t)) if t else 1 for _,_,t in variants])
    n = 2*round(HZ/(2*hz))
    phase = np.arange(n)*2*np.pi/n
    wave = np.sin(phase)
    wave[n//2] = 0
    x = np.zeros_like(origins)
    v = x.copy()
    integral = x.copy()
    speeds = []
    peak = x.copy()
    outside = np.zeros(len(x), dtype=int)
    amp = 2/7.5
    for k in range(7*n):
        if k >= 2*n:
            speeds.append(v)
        outside += (origins+x < lo) | (origins+x > hi)
        x,v,integral = step(x,v,integral,amp*wave[k%n],origins,params,decay)
        peak = np.maximum(peak, abs(x)*360)
    speeds = np.array(speeds)
    harmonic = 2*np.mean(speeds*np.tile(np.exp(-1j*phase),5)[:,None],axis=0)*1j/amp
    rmse = 7.5*np.mean((speeds-amp*np.tile(wave,5)[:,None])**2,axis=0)**.5
    for (i,name,tau), h, err, count, excursion in zip(variants,harmonic,rmse,outside,peak):
        yield [hz,{0:'base',2:'ramp',3:'ramp2',4:'bounded'}[i], name, tau, round(abs(h),6),
               round(-np.angle(h,deg=True),4) if abs(h)>=.1 else '',round(err,6),count,round(excursion,6)]


if __name__ == '__main__':
    with open('sine.csv','w') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['hz','model','start','tau_ms','gain','lag_deg','rmse_rpm','ticks_outside','peak_deg'])
        for hz in (1, 1.5, 2):
            out.writerows(compare(hz))
