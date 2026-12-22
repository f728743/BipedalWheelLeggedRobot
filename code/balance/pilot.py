from multiprocessing import get_context
from itertools import product
from collections import Counter
from disturbances import experiment, packs, metrics
from tuned import Controller,weights

tests = [('push_N',20,.5),('pressure_N',4,.5),('pressure_N',4,.3),
         ('offset_mm',3,.3),('offset_mm',10,.3),('slope_deg',1,.15),
         ('outage_ms',300,.3),('push_loss_ms',200,.3),('push_N',10,.2),
         ('pressure_N',2,.2),('slope_deg',4,.3),('offset_mm',20,.3)]


def score(args):
    p,(e,v,c),seed,i = args
    ctrl = None if i==-1 else Controller(p,i)
    tr,start = experiment(p,c,e,v,seed,ctrl)
    return i,(e,v,c),metrics(tr,start)[0]


if __name__=='__main__':
    with get_context('spawn').Pool(6) as pool:
        results = list(pool.imap(score,product(packs,tests,range(100,103),range(-1,len(weights))),chunksize=3))
    for t in tests:
        print(t,*[(sum(r=='pass' for j,u,r in results if j==i and u==t),sum(r=='cutoff' for j,u,r in results if j==i and u==t)) for i in range(-1,len(weights))])
