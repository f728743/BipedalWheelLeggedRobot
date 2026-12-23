"""Ошибка вводится только в канал скорости оси перед обоими наблюдателями и LQR."""
from collections import deque
import csv
from itertools import product
from multiprocessing import get_context
import numpy as np
from balance import DT
from reserve_pilot import measure, packs
from reserve_run import fields
from reserve_validation import jobs as previous
from settle import Reserve, Settle


profiles = [('exact',0),('noise_mps',.002),('noise_mps',.005),('noise_mps',.01),
            ('noise_mps',.02),('bias_mps',-.01),('bias_mps',-.005),('bias_mps',.005),
            ('bias_mps',.01),('scale_pct',-5),('scale_pct',5),('delay_ms',5),('delay_ms',10)]
scenarios = [(.3,20,0),(.4,20,0),(.4,-10,4),(.4,10,-4),(.15,0,2),(.4,0,0)]
header = 'pack cap_Nm offset_mm slope_deg seed kind level version relative error_deg tail_m tail_mps'.split()+fields


class Sensor:
    def __init__(self, ctrl, seed, kind, value):
        self.ctrl = ctrl
        self.kind = kind
        self.value = value
        if kind=='noise_mps':
            rng = np.random.default_rng([seed,20261222])
            self.errors = iter(rng.normal(0,value,6000))
        if kind=='delay_ms':
            self.queue = deque([0.]*round(value/(1000*DT)))

    def __call__(self,x,p,v,w,cap):
        if self.kind=='noise_mps':
            v += next(self.errors)
        elif self.kind=='bias_mps':
            v += self.value
        elif self.kind=='scale_pct':
            v *= 1+self.value/100
        elif self.kind=='delay_ms':
            self.queue.append(v)
            v = self.queue.popleft()
        else:
            assert self.kind=='exact'
        return self.ctrl(x,p,v,w,cap)


def cases():
    for pack,(cap,dx,slope),seed in product(packs,scenarios,range(1100,1110)):
        yield pack,cap,dx,slope,seed


def probe(job):
    k,(kind,value),factory = job
    def instrument(pack):
        return Sensor(factory(pack),k[-1],kind,value)
    return [*k,kind,value,factory.__name__,*measure(k,instrument)]


if __name__ == '__main__':
    with get_context('spawn').Pool(5) as pool:
        for name,grid in [('settle_validation',product(previous(),[profiles[0]],(Settle,))),
                          ('speed_errors',product(cases(),profiles,(Reserve,Settle)))]:
            with open(name+'.csv','w',newline='') as f:
                out = csv.writer(f,lineterminator='\n')
                out.writerow(header)
                out.writerows(pool.imap(probe,grid,chunksize=4))
