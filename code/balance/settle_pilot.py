"""Изменяем только вес положения в матрице Q."""
import csv
from itertools import product
from functools import partial
from multiprocessing import get_context
from settle import Settle
from reserve_pilot import measure, packs
from reserve_run import fields


def probe(job):
    return [*job,*measure(job[:-2],partial(Settle,weight=job[-2],duration=job[-1]))]


if __name__ == '__main__':
    weights = (10,14,18,24,32,48,64,96,128)
    configs = [(q,0) for q in weights]+[(64,t) for t in (.1,.25,.5)]
    jobs = [(p,c,d,z,s,q,t) for p,(c,d,z),s,(q,t) in product(packs,
            [(.4,-10,4),(.3,20,0),(.4,20,0)],(10,21,703),configs)]
    with get_context('spawn').Pool(6) as pool, open('settle_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm offset_mm slope_deg seed weight duration_s relative error_deg tail_m tail_mps'.split()+fields)
        rows = pool.map(probe,jobs)
        out.writerows(rows)
        for q,t in configs:
            g=[r for r in rows if r[5:7]==[q,t]]
            print(q,t,sum(r[7]=='pass' for r in g),*[round(max(r[10] for r in g if r[2]==d),5) for d in (-10,20)],max(r[12] for r in g))
