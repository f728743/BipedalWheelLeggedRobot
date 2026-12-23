"""Скорость начальной поправки при совместном смещении и уклоне."""
import csv
from itertools import product
from multiprocessing import get_context
from adaptive_validation import check, packs
from smooth import Smooth

seeds = [*range(600,605),*range(700,705)]


def probe(job):
    pack,seed,rate = job
    ctrl = Smooth(pack)
    ctrl.slew = rate
    return [*job,*check(pack,-10,4,0,seed,lambda _:ctrl)]


if __name__ == '__main__':
    rates = [.12,.16,.2,.24,.28,.32,.4,.5,.6,.8,1.]
    with get_context('spawn').Pool(6) as pool, open('early_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack seed rate relative end_s eq_deg estimate_end_deg error_deg tail_m tail_mps'.split())
        rows = pool.map(probe, product(packs,seeds,rates))
        out.writerows(rows)
        for rate in rates:
            group = [r for r in rows if r[2]==rate]
            print(rate,sum(r[3]=='pass' for r in group),*[round(max(r[i] or 99 for r in group),4) for i in (-3,-2,-1)])
