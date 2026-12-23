"""Повтор дополнительных случаев Smooth и проверка обоих знаков на новых seed."""
import csv
from itertools import product
from multiprocessing import get_context
from math import degrees
import numpy as np
from early import Early
from smooth import Smooth
from adaptive_run import equilibrium, packs
from disturbances import simulate, plant, system, mix


def test(job):
    pack,cap,dx,slope,seed,factory = job
    ctrl = factory(pack)
    eq = equilibrium(pack,dx,slope)
    tr = simulate(plant(pack,dx,slope),system(pack)[1],mix,seed,cap,angle=0,controller=ctrl)
    tail = tr[599:]
    error = max(abs(tail[:,2]-eq),default=np.nan)
    x,v = np.max(abs(tail[:,[1,3]]),axis=0) if len(tail) else (np.nan,np.nan)
    result = 'pass' if error <= 1 and x <= .1 and v <= .05 else 'fail'
    if abs(tr[-1,2])>=30:
        result = 'cutoff'
    return [*job[:-1],factory.__name__,result,tr[-1,0],eq,degrees(ctrl.angle),error,x,v,
            *np.max(abs(tr[:,[2,1,3,4]]),axis=0),tr[:,5].mean()]


def cases():
    with open('smooth_validation.csv') as f:
        for r in csv.DictReader(f):
            if r['version']=='Smooth' and r['force_N']=='0':
                yield (r['pack'],float(r['cap_Nm']),int(r['offset_mm']),int(r['slope_deg']),int(r['seed']))
    for p,sign,s in product(packs,(1,-1),range(900,930)):
        yield p,.4,-10*sign,4*sign,s


if __name__ == '__main__':
    jobs = [(*k,factory) for k in cases() for factory in (Smooth,Early)]
    with get_context('spawn').Pool(4) as pool, open('early_validation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm offset_mm slope_deg seed version relative end_s eq_deg estimate_end_deg error_deg tail_m tail_mps peak_deg peak_m peak_mps peak_Nm sat_fraction'.split())
        out.writerows(pool.imap(test,jobs,chunksize=4))
