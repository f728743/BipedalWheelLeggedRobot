import csv
from itertools import product
from multiprocessing import get_context
from recovery import Recovery,Sharp
from disturbances import packs,experiment,metrics

cases = [('push_N',f,c) for f,c in [(5,.096),(10,.096),(15,.2),(20,.3),(20,.4),(20,.5)]] + [('pressure_N',4,.3),('pressure_N',4,.5),('pressure_N',6,.5),('outage_ms',300,.096)]
options = [None,(.65,3),(.45,3),(.65,4)]


def test(args):
    p,(e,v,c),seed,idx = args
    ctrl = Recovery(p,*options[idx]) if idx else Sharp(p)
    tr,start = experiment(p,c,e,v,seed,ctrl)
    return [p,e,v,c,seed,idx,metrics(tr,start)[0]]


if __name__=='__main__':
    with get_context('spawn').Pool(5) as pool, open('recovery_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack event level cap seed variant result'.split())
        rows = list(pool.imap(test,product(packs,cases,range(400,406),range(len(options))),chunksize=4))
        out.writerows(rows)
        for i in range(len(options)):
            g = [r for r in rows if r[-2]==i]
            print(i,sum(r[-1]=='pass' for r in g),sum(r[-1]=='cutoff' for r in g))
