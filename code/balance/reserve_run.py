"""Полная парная сетка с пиками на интервале от старта до 3 с."""
import csv
from functools import partial
from multiprocessing import get_context
from math import degrees
from adaptive_run import equilibrium, experiment, metrics, np, read
from early import Early


def peaks(tr,commands,cap):
    velocity,torque = np.max(abs(tr[:600,[3,4]]),axis=0)
    command = max(map(abs,commands[:600]))
    return [velocity,torque,cap-torque,command,cap-command]


def simulate_trace(factory,pack,scenario):
    ctrl = factory(pack)
    commands = []

    def record(*args):
        cmd = ctrl(*args)
        commands.append(cmd)
        return cmd

    record.receive = getattr(ctrl,"receive",None)
    tr,start = scenario(record)
    return ctrl,tr,start,commands


def run(k,factory):
    p,c,e,z,s = k
    eq = equilibrium(p,z if e=='offset_mm' else 0,z if e=='slope_deg' else 0)
    ctrl,tr,start,commands = simulate_trace(factory,p,lambda record:experiment(*k,controller=record))
    return [*k,*metrics(tr,start),*np.max(abs(tr[:,[2,1,3]]),axis=0),
            eq,degrees(ctrl.angle),max(abs(tr[start-1:,2]-eq),default=np.nan),
            *peaks(tr,commands,c)]


fields = 'first_mps first_Nm margin_Nm command_Nm command_margin_Nm'.split()


def replay(filename,factory):
    base = read('early.csv')
    with get_context('spawn').Pool(6) as pool, open(filename,'w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow([*next(iter(base.values())),*fields])
        for row in pool.imap(partial(run,factory=factory),base,chunksize=5):
            out.writerow(row)
            if row[4]==29:
                f.flush()


if __name__ == '__main__':
    replay('reserve_base.csv',Early)
