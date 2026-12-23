"""Подбор прогноза по независимым от основной проверки seed."""
from functools import partial
from itertools import product
from multiprocessing import get_context
import csv
from speed_errors import Sensor, scenarios, packs, measure, header
from velocity import Velocity, Settle


def trial(job):
    k,kind,value,lead = job
    factory = Settle if lead is None else partial(Velocity,lead=lead)
    def instrument(pack):
        return Sensor(factory(pack),k[-1],kind,value)
    return [*k,kind,value,'Settle' if lead is None else lead,*measure(k,instrument)]


if __name__ == '__main__':
    grid = [(p,c,d,z,s) for p,(c,d,z),s in product(packs,scenarios,range(1200,1203))]
    leads = [None,0,.25,.5,.75]
    tests = [('noise_mps',.02),('delay_ms',10)]
    jobs = [(k,t,v,l) for k,(t,v),l in product(grid,tests,leads)]
    with get_context('spawn').Pool(6) as pool, open('velocity_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow([*header[:7],'lead',*header[8:]])
        rows = pool.map(trial,jobs)
        out.writerows(rows)
        for i in range(len(leads)):
            g = rows[i::len(leads)]
            print(leads[i],sum(r[8]=='pass' for r in g),sum(r[8]=='cutoff' for r in g),max(r[11] for r in g if r[8]=='pass'))
