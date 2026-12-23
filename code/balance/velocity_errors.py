"""Парная проверка регуляторов. Истинная скорость используется только для оценки."""
import csv
from itertools import product
from multiprocessing import get_context
from math import sqrt
from speed_errors import Sensor, cases, profiles, header, measure, previous
from velocity import VelocityFilter, Settle


class Instrument:
    def __init__(self,pack,seed,kind,value,mode):
        self.ctrl = Settle(pack)
        self.sensor = Sensor(lambda x,p,v,w,c:v,seed,kind,value)
        self.filter = None if mode=='Settle' else VelocityFilter(lead=0 if mode=='Mean' else .5)
        self.n = self.changed = 0
        self.raw_sq = self.filtered_sq = 0.

    def __call__(self,x,p,v,w,cap):
        raw = self.sensor(x,p,v,w,cap)
        estimate = self.filter.update(x,raw) if self.filter else raw
        self.n += 1
        self.changed += estimate!=raw
        self.raw_sq += (raw-v)**2
        self.filtered_sq += (estimate-v)**2
        return self.ctrl(x,p,estimate,w,cap)


def trial(job):
    k,(kind,value),mode = job
    ctrl = Instrument(k[0],k[-1],kind,value,mode)
    row = measure(k,lambda _:ctrl)
    return [*k,kind,value,mode,*row,ctrl.n,ctrl.changed,
            sqrt(ctrl.raw_sq/ctrl.n),sqrt(ctrl.filtered_sq/ctrl.n)]


if __name__ == '__main__':
    with get_context('spawn').Pool(5) as pool:
        for name,grid in [('velocity_validation',product(previous(),[profiles[0]],('Velocity',))),
                          ('velocity_errors',product(cases(),profiles,('Settle','Velocity'))),
                          ('velocity_delay',product(cases(),profiles[-2:],('Mean',)))]:
            with open(name+'.csv','w',newline='') as f:
                out = csv.writer(f,lineterminator='\n')
                out.writerow([*header,'steps','changed','raw_rmse','estimate_rmse'])
                out.writerows(pool.imap(trial,grid,chunksize=4))
