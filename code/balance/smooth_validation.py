"""Проверка обоих знаков уклона на новых seed и повтор дополнительных сценариев."""
import csv
from itertools import product
from multiprocessing import get_context
from adaptive_validation import check
from adaptive_run import experiment, equilibrium, Adaptive, Recovery
from smooth import Smooth
from math import degrees
import numpy as np


def probe(job):
    slope,seed,factory = job
    ctrl = factory('Molicel')
    tr,start = experiment('Molicel',.15,'slope_deg',slope,seed,ctrl)
    eq = equilibrium('Molicel',0,slope)
    tail = tr[start-1:]
    error = max(abs(tail[:,2]-eq),default=np.nan)
    x,v = (np.max(abs(tail[:,[1,3]]),axis=0) if len(tail) else (np.nan,np.nan))
    result = 'pass' if error <= 1 and x <= .1 and v <= .05 else 'fail'
    if abs(tr[-1,2]) >= 30:
        result = 'cutoff'
    return ['Molicel',.15,0,slope,0,seed,factory.__name__,result,tr[-1,0],eq,
            degrees(getattr(ctrl,'angle',0)),error,x,v]


def extra(row):
    pack,dx,slope,force,seed = row[:5]
    return [pack,.4,dx,slope,force,seed,'Smooth',
            *check(pack,int(dx),int(slope),int(force),int(seed),Smooth)]


if __name__ == '__main__':
    with open('adaptive_validation.csv') as f:
        header,*rows = list(csv.reader(f))
    with get_context('spawn').Pool(4) as pool, open('smooth_validation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['pack','cap_Nm',*header[1:]])
        jobs = product((2,-2),range(800,830),(Recovery,Adaptive,Smooth))
        out.writerows(pool.map(probe,jobs))
        out.writerows(pool.map(extra,[r for r in rows if r[5]=='Adaptive']))
