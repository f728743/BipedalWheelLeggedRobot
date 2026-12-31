"""Две батареи, одно положение ног, парные опыты по 30 секунд."""
import csv
from functools import lru_cache
from itertools import product
from multiprocessing import get_context
from balance import R, DT, model, gain, np
from imperfections import simulate, metrics, mix
from imu_age import Timed
from knee75 import body, PACKS, OUT
from tuned import weights

VARIANTS = dict(nominal={}, light=dict(lock_g=0.), heavy=dict(lock_g=30.),
                back=dict(shift_mm=-20.), front=dict(shift_mm=20.),
                low=dict(leg_factor=1.25), high=dict(leg_factor=.75),
                closed=dict(knee=74.), opened=dict(knee=76.))
CAPS = (.096, .15, .2, .3, .4, .5)
SEEDS = range(3600,3610)
HEADER = ('pack variant gains mode imu_ms cap_Nm event level seed result end_s tail_deg tail_m '
          'tail_mps sat_fraction peak_deg peak_m peak_mps peak_Nm command_peak_Nm '
          'command_sat_ticks backup_ticks eq_deg tail_eq_deg').split()


@lru_cache(None)
def gains(pack, knee=75):
    # Линеаризация при ЦМ над W. В самом опыте ноль угла задан корпусом.
    b = body(pack, knee=knee)
    plant = model(b.total, b.h, inertia=b.inertia)
    return {i: tuple(map(float, gain(plant, (i,*weights[2][1:])))) for i in (10,14,18,26,64)}


def configuration(pack, variant):
    if isinstance(variant, int):
        return body(pack, knee=variant)
    return body(pack, **VARIANTS[variant])


@lru_cache(None)
def plant(pack, variant):
    b = configuration(pack, variant)
    return model(b.total, b.z, offset=b.x, inertia=b.inertia)


class Locked(Timed):
    def __init__(self, pack, age, mode, version, knee=75):
        super().__init__(pack, age, mode)
        self.commands = []
        if version == 'old':
            return
        assert version == 'new'
        # При изменениях нагрузки оценка и LQR остаются номинальными.
        b, k = body(pack, knee=knee), gains(pack, knee)
        c = self.ctrl
        c.k = c.normal = c.initial_gain = self.local.k = k[14]
        c.base, c.return_gain = k[10], k[64]
        c.fast = self.standard = k[18]
        self.strong = k[26]
        m, h, total = b.total-.9, b.h, b.total+.25
        inertia = b.inertia + m*h*h
        for obs in (c, c.preview):
            obs.linear, obs.angular = total*R/2, m*h*R/2
            obs.cv = (R*total+m*h)/(m*9.81*h)
            obs.cw = (inertia+m*R*h)/(m*9.81*h)
        c.mass_factor = c.cv*m*9.81*h/(R+h)
        for prediction in (self.forecast, self.backup):
            if prediction:
                prediction.configure(m, total, h, inertia)

    def __call__(self, x, p, v, w, cap):
        if not self.commands:
            # Старт из покоя, фильтры получают первое зашумлённое измерение.
            self.ctrl.pitch = self.local.pitch = p
        u = super().__call__(x, p, v, w, cap)
        self.commands.append(u)
        return u


def jobs():
    events = [('rest', 0), ('push_N', 5), ('push_N', -5), ('push_N', 15), ('push_N', -15),
              ('push_N', 20), ('push_N', -20), ('pressure_N', 4), ('pressure_N', -4),
              ('push_loss_ms', 200)]
    for pack in PACKS:
        for cap, angle, seed in product(CAPS, (0, 3, -3, 5, -5, 10, -10), SEEDS):
            yield pack, 'nominal', 'new', 'raw', 0, cap, 'start_deg', angle, seed
        for age, mode in ((0,'raw'), (5,'raw'), (5,'dual'), (10,'raw'), (10,'dual')):
            for (event, level), seed in product(events, SEEDS):
                yield pack, 'nominal', 'new', mode, age, .3, event, level, seed
        for (event, level), seed in product(events, SEEDS):
            yield pack, 'nominal', 'old', 'raw', 0, .3, event, level, seed
        for variant, (event, level), seed in product(VARIANTS, events[:3], SEEDS):
            if variant != 'nominal':
                yield pack, variant, 'new', 'raw', 0, .3, event, level, seed

    for pack, age, mode, angle, seed in product(PACKS, (5,10), ('raw','dual'), (3,-3,5,-5), SEEDS):
        yield pack, 'nominal', 'new', mode, age, .3, 'start_deg', angle, seed


def trace(job):
    pack, variant, version, mode, age, cap, event, level, seed = job
    if version == 'matched':
        assert isinstance(variant, int)
        ctrl = Locked(pack, age//5, mode, 'new', knee=variant)
    else:
        ctrl = Locked(pack, age//5, mode, version)
    angle = level if event == 'start_deg' else 0
    loss = level//5 if event == 'push_loss_ms' else 0
    force = 5 if loss else level if event in ('push_N', 'pressure_N') else 0
    ticks = 400 if event == 'pressure_N' else 20 if force else 0
    start = (200+max(ticks, loss) if force else 0)+600
    tr = simulate(plant(pack, variant), gains(pack)[14], mix, seed, cap, angle=angle,
                  force=force, ticks=ticks, outage=loss, controller=ctrl)
    return tr, start, np.array(ctrl.commands), ctrl.local.used


def trial(job):
    tr, start, cmd, used = trace(job)
    eq = configuration(job[0], job[1]).pitch
    err = max(abs(tr[start-1:,2]-eq), default=np.nan)
    return [*job, *metrics(tr, start), *np.max(abs(tr[:,[2,1,3,4]]), axis=0),
            max(abs(cmd)), np.count_nonzero(abs(cmd) >= job[5]), used, eq, err]


if __name__ == '__main__':
    with get_context('spawn').Pool(7) as pool, (OUT/'runs.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(HEADER)
        for n, row in enumerate(pool.imap(trial, jobs(), chunksize=4), 1):
            out.writerow(row)
            if n % 200 == 0:
                f.flush()
                print(n, flush=True)
