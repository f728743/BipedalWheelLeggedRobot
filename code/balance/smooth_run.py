"""Полная сетка MuJoCo, по одному новому прогону на ключ."""
import csv
from math import degrees
from multiprocessing import get_context
from adaptive_run import equilibrium, experiment, metrics, np, read
from smooth import Smooth


def run(k, factory=Smooth):
    p,c,e,z,s = k
    eq = equilibrium(p,z if e=='offset_mm' else 0,z if e=='slope_deg' else 0)
    ctrl = factory(p)
    tr,start = experiment(*k,controller=ctrl)
    return [*k,*metrics(tr,start),*np.max(abs(tr[:,[2,1,3]]),axis=0),
            eq,degrees(ctrl.angle),max(abs(tr[start-1:,2]-eq),default=np.nan)]


def replay(filename, factory):
    from functools import partial
    base = read('recovery.csv')
    with get_context('spawn').Pool(6) as pool, open(filename,'w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow([*next(iter(base.values())),'eq_deg','estimate_end_deg','error_deg'])
        for row in pool.imap(partial(run,factory=factory),base,chunksize=5):
            out.writerow(row)
            if row[4]==29:
                f.flush()


if __name__ == '__main__':
    replay('smooth.csv', Smooth)
