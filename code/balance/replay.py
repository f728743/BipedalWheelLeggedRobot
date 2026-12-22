"""Парный прогон по исходному журналу без изменения критериев."""
import csv
from multiprocessing import get_context
from disturbances import experiment, metrics, np
from tuned import Controller


def key(r):
    return r['pack'],float(r['cap_Nm']),r['event'],float(r['level']),int(r['seed'])


def trial(args, factory=Controller):
    tr,start = experiment(*args, controller=factory(args[0]))
    return [*args,*metrics(tr,start),*np.max(abs(tr[:,[2,1,3]]),axis=0)]


def replay(filename, factory):
    from functools import partial
    with open('disturbances.csv') as f:
        reader = csv.DictReader(f)
        jobs = list(map(key,reader))
    assert len(set(jobs))==len(jobs)==10440
    with get_context('spawn').Pool(6) as pool, open(filename,'w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(reader.fieldnames)
        for row in pool.imap(partial(trial,factory=factory),jobs,chunksize=5):
            out.writerow(row)
            if row[4]==29:
                f.flush()


if __name__ == '__main__':
    replay('tuned.csv', Controller)
