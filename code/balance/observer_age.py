"""При фактических 10 мс меняется только заданный возраст пакета."""
from itertools import product
from multiprocessing import get_context
from math import sqrt
import csv
from encoder import Packet, Observer
from speed_errors import cases, measure
from reserve_run import fields


def trial(job):
    k,assumed = job
    packet = Packet(k[0],.0001,2,Observer)
    packet.ctrl = Observer(k[0],.0001,assumed)
    row = measure(k,lambda _:packet)
    return [*k,assumed,*row,packet.n,sqrt(packet.error/packet.n)]


if __name__ == '__main__':
    with get_context('spawn').Pool(3) as pool, open('observer_age.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm offset_mm slope_deg seed assumed_ticks relative error_deg tail_m tail_mps'.split()
                     +fields+['steps','estimate_rmse'])
        out.writerows(pool.imap(trial,product(cases(),range(5)),chunksize=4))
