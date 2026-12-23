"""Повтор дополнительных случаев Early и новые парные испытания обоих знаков."""
from itertools import product
from multiprocessing import get_context
import csv
from early_validation import cases, packs
from reserve_pilot import measure, Early, Reserve
from reserve_run import fields


def jobs():
    yield from cases()
    for p,sign,s in product(packs,(1,-1),range(1000,1030)):
        yield p,.4,-10*sign,4*sign,s


def trial(job):
    k,factory = job
    return [*k,factory.__name__,*measure(k,factory)]


if __name__ == '__main__':
    with get_context('spawn').Pool(4) as pool, open('reserve_validation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm offset_mm slope_deg seed version relative error_deg tail_m tail_mps'.split()+fields)
        out.writerows(pool.imap(trial,product(jobs(),(Early,Reserve)),chunksize=4))
