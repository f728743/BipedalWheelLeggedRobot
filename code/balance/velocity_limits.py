"""Дополнительная чувствительность к округлению положения при задержке скорости."""
from itertools import product
from multiprocessing import get_context
import csv
from speed_errors import Sensor, cases, measure, header
from velocity import Velocity, Settle


def trial(job):
    k,step,factory = job
    def instrument(pack):
        delayed = Sensor(factory(pack),k[-1],'delay_ms',10)
        def record(x,p,v,w,cap):
            measured = round(x/step)*step if step else x
            return delayed(measured,p,v,w,cap)
        return record
    return [*k,'position_m',step,factory.__name__,*measure(k,instrument)]


if __name__ == '__main__':
    grid = product(cases(),(.00001,.00005,.0001),(Settle,Velocity))
    with get_context('spawn').Pool(3) as pool, open('velocity_limits.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(header)
        out.writerows(pool.imap(trial,grid,chunksize=4))
