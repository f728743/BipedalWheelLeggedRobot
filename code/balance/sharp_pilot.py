from multiprocessing import get_context
from itertools import product
from sharp import Sharp,Controller
from disturbances import experiment,metrics,packs
import csv

cases = [('push_N',f,c) for f,c in [(5,.096),(10,.15),(10,.2),(15,.2),(15,.3),(20,.3),(20,.4),(20,.5)]] + [('pressure_N',4,.3),('pressure_N',4,.5),('pressure_N',6,.5),('push_loss_ms',200,.3),('outage_ms',300,.3)]
ratios = [0,.9,1.3,1.6,1.7,1.8,1.9]


def test(args):
    p,(e,v,c),s,r = args
    ctrl = Sharp(p,r) if r else Controller(p)
    tr,start = experiment(p,c,e,v,s,ctrl)
    return [p,e,v,c,s,r,metrics(tr,start)[0],max(abs(tr[:,1]))]


if __name__=='__main__':
    with get_context('spawn').Pool(6) as pool, open('sharp_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack event level cap seed ratio result peak_m'.split())
        out.writerows(pool.imap(test,product(packs,cases,range(300,306),ratios),chunksize=3))
