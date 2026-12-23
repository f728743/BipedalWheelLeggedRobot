"""Подбор постоянной времени по потерям относительно Recovery."""
import csv
from multiprocessing import get_context
from adaptive_compare import relative, read, experiment, Adaptive
from smooth import Smooth
from balance import DT
from math import degrees


def losses():
    old, new = read('recovery.csv'), read('adaptive.csv')
    keys = [k for k,b in new.items() if relative(old[k],b['old_error_deg'])
            and not relative(b,b['error_deg'])]
    assert len(keys) == 12
    return keys


def probe(job):
    k,tau = job
    ctrl = Smooth(k[0],tau) if tau else Adaptive(k[0])
    angles = []

    def record(*args):
        cmd = ctrl(*args)
        angles.append(ctrl.angle)
        return cmd

    tr,start = experiment(*k,controller=record)
    from adaptive_run import equilibrium
    eq = equilibrium(k[0],0,k[3])
    tail = tr[start-1:]
    return [*k,tau,next(i*DT for i,a in enumerate(angles) if a),
            max(abs(tail[:,2]-eq)),max(abs(tail[:,1])),max(abs(tail[:,3])),
            abs(degrees(angles[-1])-eq),max(abs(tr[:,2]))]


if __name__ == '__main__':
    jobs = [(k,tau) for k in losses() for tau in (0,.25,.5,1,2,3,4,5,6,8,10)]
    with get_context('spawn').Pool(6) as pool, open('smooth_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm event level seed tau_s start_s error_deg tail_m tail_mps final_error_deg peak_deg'.split())
        out.writerows(pool.map(probe,jobs))
