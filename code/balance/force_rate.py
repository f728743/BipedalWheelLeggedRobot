"""Вес задержанной разностной скорости в локальном регуляторе."""
from multiprocessing import get_context
from force_run import Loop
from reserve_run import run,read
import csv


def trial(job):
    k,weight = job
    def factory(pack):
        loop = Loop(pack)
        loop.local.speed_weight = weight
        return loop
    return [weight,*run(k,factory)]


if __name__=='__main__':
    base = read('observer.csv')
    keys = [k for k in base if k[1:4]==(.096,'push_loss_ms',200)]
    with get_context('spawn').Pool(7) as pool, open('force_rate.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['weight',*next(iter(base.values()))])
        for weight in [1,.9,.8]:
            rows = pool.map(trial,[(k,weight) for k in keys])
            out.writerows(rows)
            print(weight,sum(r[6]=='pass' for r in rows),flush=True)
