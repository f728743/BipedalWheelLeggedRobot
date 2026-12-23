"""Парная сетка с дополнительной оценкой относительно физического равновесия."""
import csv
import math
from multiprocessing import get_context
from adaptive import Adaptive
from recovery import Recovery
from balance import R
from disturbances import experiment, packs, metrics, np
from compare import read


def equilibrium(pack, offset_mm, slope_deg):
    total = packs[pack]
    offset = offset_mm/1000
    lever = R*total*math.sin(math.radians(slope_deg))/(total-.9)
    return math.degrees(math.asin(lever/math.hypot(.18,offset))-math.atan2(offset,.18))


def run(args):
    p,c,e,z,s = args
    eq = equilibrium(p,z if e=='offset_mm' else 0,z if e=='slope_deg' else 0)
    ctrl = Adaptive(p)
    tr,start = experiment(*args,controller=ctrl)
    row = [*args,*metrics(tr,start),*np.max(abs(tr[:,[2,1,3]]),axis=0)]
    def error(trace):
        return max(abs(trace[start-1:,2]-eq),default=np.nan)
    old = experiment(*args,controller=Recovery(p))[0] if eq else None
    return [*row,eq,math.degrees(ctrl.angle),error(tr),error(old) if eq else None]


if __name__ == '__main__':
    base = read('recovery.csv')
    with get_context('spawn').Pool(6) as pool, open('adaptive.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow([*next(iter(base.values())),'eq_deg','estimate_end_deg','error_deg','old_error_deg'])
        for row in pool.imap(run,base,chunksize=5):
            if row[-1] is None:
                row[-1] = base[tuple(row[:5])]['tail_deg']
            out.writerow(row)
            if row[4]==29:
                f.flush()
