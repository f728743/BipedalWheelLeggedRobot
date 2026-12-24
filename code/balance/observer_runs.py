"""Сравнения на общей сетке энкодера и прежних профилях."""
import csv
from itertools import product
from multiprocessing import get_context
from encoder import trial,Observer,Velocity
from observer_pilot import header
from speed_errors import cases, profiles, probe, header as speed_header
from reserve_validation import jobs as previous
from balance import R
from math import tau

# Расчётный шаг при условных 16384 отсчётах на оборот колеса.
steps = (tau*R/16384,.0001)
ages = (0,1,2,4)
limits = (.00001,.00005,.0001)


def save(pool,name,columns,fn,grid):
    with open(name+'.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(columns)
        out.writerows(pool.imap(fn,grid,chunksize=4))


if __name__ == '__main__':
    with get_context('spawn').Pool(5) as pool:
        save(pool,'observer_joint',header,trial,
             product(cases(),steps,ages,(Velocity,Observer),(None,),(False,)))
        save(pool,'observer_limits',header,trial,
             product(cases(),limits,(2,),(Velocity,Observer),(None,),(True,)))
        save(pool,'observer_errors',speed_header,probe,product(cases(),profiles,(Observer,)))
        save(pool,'observer_validation',speed_header,probe,product(previous(),[profiles[0]],(Observer,)))
