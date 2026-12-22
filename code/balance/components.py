"""Отключение по одному компоненту, независимые от основной серии seed."""
import csv
from itertools import product
from multiprocessing import get_context
from tuned import Controller
from disturbances import experiment, packs, metrics, np

variants = {'full':{},'no_filter':{'filtered':False},'no_integral':{'integral':False},
            'fixed_limit':{'adaptive':False},'old_gain':{'index':0}}
cases = [('push_N',10,.2),('push_N',15,.3),('pressure_N',4,.5),
         ('offset_mm',3,.3),('slope_deg',2,.3),('outage_ms',300,.3)]


def run(args):
    p,(e,v,c),s,variant = args
    ctrl = Controller(p,**variants[variant])
    tr,start = experiment(p,c,e,v,s,ctrl)
    assert np.max(abs(tr[:,4]))<=c
    row = metrics(tr,start)
    return [p,e,v,c,s,variant,row[0],row[2],row[3],abs(tr[-200:,1]).mean()]


if __name__=='__main__':
    with get_context('spawn').Pool(3) as pool, open('components.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack event level cap_Nm seed variant result tail_deg tail_m last_second_abs_m'.split())
        out.writerows(pool.imap(run,product(packs,cases,range(200,210),variants),chunksize=5))
