"""Новые seed и обратное направление толчка, без подбора коэффициентов."""
import csv
from itertools import product
from multiprocessing import get_context
from recovery import Recovery
from tuned import Controller
from disturbances import experiment, packs, metrics

points = [(5,.096),(10,.15),(10,.2),(15,.2),(15,.3),(20,.3),(20,.4),(20,.5)]


def pair(job):
    p,(force,c),s = job
    results = []
    for factory in (Controller,Recovery):
        tr,start = experiment(p,c,'push_N',-force,s,factory(p))
        results.append(metrics(tr,start)[0])
    return [p,-force,c,s,*results]


if __name__=='__main__':
    with get_context('spawn').Pool(3) as pool, open('sharp_validation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack force_N cap_Nm seed tuned recovery'.split())
        out.writerows(pool.imap(pair,product(packs,points,range(500,510)),chunksize=2))
