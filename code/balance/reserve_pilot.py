"""Один изменяемый параметр между соседними этапами подбора."""
import csv
from itertools import product
from multiprocessing import get_context
from early_validation import plant, system, mix, simulate, packs, equilibrium
from reserve_run import simulate_trace, peaks
from reserve import Reserve
from early import Early
import numpy as np


def measure(k, factory):
    pack,cap,dx,slope,seed = k

    def scenario(record):
        return simulate(plant(pack,dx,slope),system(pack)[1],mix,seed,cap,
                        angle=0,controller=record),600
    _,tr,start,commands = simulate_trace(factory,pack,scenario)
    eq = equilibrium(pack,dx,slope)
    tail = tr[start-1:]
    error = max(abs(tail[:,2]-eq),default=np.nan)
    x,v = np.max(abs(tail[:,[1,3]]),axis=0) if len(tail) else (np.nan,np.nan)
    result = 'pass' if error <= 1 and x <= .1 and v <= .05 else 'fail'
    if abs(tr[-1,2])>=30:
        result = 'cutoff'
    return [result,error,x,v,*peaks(tr,commands,cap)]


def probe(job):
    k,config = job[:5],job[5]
    factory = (lambda p: Reserve(p,*config)) if config else Early
    return [*k,*(config or (0,0,1,k[1])),*measure(k,factory)]


if __name__ == '__main__':
    configs = [(),(8,.6,1,1),(8,.4,1,1),(8,.3,1,1),(8,.25,1,1),
               (8,.3,.9,1),(8,.3,.9,.32),(8,.3,.9,.30),(8,.3,.9,.28),(8,.25,.9,.32),(8,.22,.9,.32),(8,.2,.9,.32)]
    jobs = [(p,c,d,z,s,k) for p,(c,d,z),s,k in product(packs,
            [(.4,-10,4),(.3,20,0),(.5,20,0)],(600,601,703),configs)]
    from reserve_run import fields
    with get_context('spawn').Pool(4) as pool, open('reserve_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm offset_mm slope_deg seed half rate fraction ceiling relative error_deg tail_m tail_mps'.split()+fields)
        rows = pool.map(probe,jobs)
        out.writerows(rows)
        for i,k in enumerate(configs):
            group = rows[i::len(configs)]
            print(k,sum(r[9]=='pass' for r in group),np.round(np.max([r[12:15] for r in group],axis=0),4))
