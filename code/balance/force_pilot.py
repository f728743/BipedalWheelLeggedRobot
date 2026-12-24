"""Подбор доли компенсации и проверка прежних потерь связи."""
from multiprocessing import get_context
from functools import partial
from collections import Counter
import csv
from force_run import Loop,exact
from reserve_run import run,read
from reserve_compare import passed


def losses():
    a,b = read('observer.csv'),read('encoder_observer.csv')
    keys = [k for k in a if k[2] in ('outage_ms','push_loss_ms') and passed(a[k]) and not passed(b[k])]
    assert len(keys)==74
    return keys


def trial(job):
    k,scale,timeout,ideal = job
    ctrl = exact if ideal else partial(Loop,compensation=scale,timeout=timeout)
    return [scale,timeout,ideal,*run(k,ctrl)]


if __name__ == '__main__':
    base = read('observer.csv')
    keys = losses()
    pilot = [k for k in base if k[:4]==('Tattu',.3,'pressure_N',4.)]
    pilot += [k for k in base if k[2]=='pressure_N' and k[3]==6 and k[1]==.5 and k[-1]<10]
    jobs = [(k,g,3,False) for g in (0,.5,.75,1,1.25) for k in pilot]
    jobs += [(k,1,t,False) for t in (3,4) for k in keys]
    jobs += [(k,1,3,True) for k in base if k[1]==.096 and k[2]=='push_loss_ms' and k[3]==200]
    with get_context('spawn').Pool(5) as pool, open('force_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['scale','timeout','ideal',*next(iter(base.values()))])
        rows = pool.map(trial,jobs)
        out.writerows(rows)
        print(Counter((r[0],r[1],r[2],r[5],r[8]) for r in rows))
