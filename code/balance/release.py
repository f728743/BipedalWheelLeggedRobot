"""Разбор снятия ±4 Н. Вмешательства по известному моменту снятия только в модели."""
import csv
import math
from functools import lru_cache
from itertools import product
from multiprocessing import get_context
from knee75_run import Locked, PACKS, SEEDS, OUT, plant, gains, model, body, gain
from imperfections import simulate, metrics, mix
from balance import R, DT, np

CAP = .3
ROOT = OUT/'release'
AFTER = ('no_extra', 'instant', 'no_dead', 'less', 'max_100')
MODES = ('base', *AFTER, 'old', 'old_lqr', 'old_observer')
FIELDS = ('tick x_m angle_deg v_mps rate_dps force_hat_N x_hat_m v_hat_mps '
          'cmd_Nm received_Nm applied_Nm neutral_Nm').split()
HEADER = ('pack pressure_N seed mode duration_ms result end_s tail_deg tail_m tail_mps sat_fraction '
          'release_deg release_dps release_x_m release_v_mps neutral_Nm force_hat_N '
          'cmd_limit_ms received_limit_ms force_below_ms mean_first20_Nm mean_first100_Nm '
          'rate100_dps angle100_deg limit_ticks_300ms peak_m peak_mps').split()


def neutral(b, p, w):
    # После снятия силы требуем нулевое угловое ускорение, включая центростременный член.
    x = b.x*math.cos(p) + b.z*math.sin(p)
    z = b.z*math.cos(p) - b.x*math.sin(p)
    m, total = b.total-.9, b.total+.25
    return m*x*(9.81-m*z*w*w/total)/(2*(1+m*z/(total*R)))


@lru_cache(None)
def position_gain(pack, weight):
    b = body(pack)
    return tuple(map(float, gain(model(b.total, b.h, inertia=b.inertia), (weight,100,4,1))))


class Probe(Locked):
    def __init__(self, pack, pressure, mode, release):
        super().__init__(pack, 0, 'raw', 'old' if mode=='old' else 'new')
        self.mode, self.release = mode, release
        self.ramp = int(mode[4:])//5 if mode.startswith("ramp") else 0
        self.sign = 1 if pressure > 0 else -1
        self.body = body(pack)
        self.samples = []
        c = self.ctrl
        if mode in ('old_lqr','old_observer'):
            old = Locked(pack, 0, 'raw', 'old')
            if mode == 'old_lqr':
                c.normal = c.initial_gain = c.k = old.ctrl.normal
                c.fast = self.standard = old.standard
                c.base, c.return_gain, self.strong = old.ctrl.base, old.ctrl.return_gain, old.strong
            else:
                for a,b in ((c,old.ctrl), (c.preview,old.ctrl.preview)):
                    a.cv,a.cw,a.linear,a.angular = b.cv,b.cw,b.linear,b.angular
                c.mass_factor = old.ctrl.mass_factor
        elif mode.startswith('weight'):
            c.normal = position_gain(pack, int(mode[6:]))

    def __call__(self, *args):
        if self.mode == 'no_extra' and len(self.commands) == self.release:
            self.ctrl.compensation = 0.
        return super().__call__(*args)

    def apply(self, n, fresh, held, p, w, cap):
        u = super().apply(n, fresh, held, p, w, cap)
        if n >= self.release:
            if self.mode == 'instant':
                return self.commands[-1]
            if self.mode == 'less':
                return min(.29, max(-.29, u))
            if self.mode == 'max_100' and n < self.release + 20:
                return -self.sign*cap
        return u

    def record(self, n, x, p, v, w, cmd, received, u):
        if self.release-100 <= n <= self.release+220:
            c = self.ctrl
            self.samples.append((n,x,math.degrees(p),v,math.degrees(w),c.force,c.x_hat,c.v_hat,
                                 cmd,received,u,neutral(self.body,p,w)))


def run(job):
    pack, pressure, seed, mode, duration = job
    ticks = duration//5
    loop = Probe(pack, pressure, mode, 200+ticks)
    tr = simulate(plant(pack,'nominal'), gains(pack)[14], mix, seed, CAP, angle=0, force=pressure,
                  ticks=ticks, controller=loop, observe=loop.record,
                  release_dead=0. if mode=='no_dead' else None, ramp_ticks=loop.ramp)
    assert loop.local.used == 0 and max(map(abs,loop.commands)) <= CAP
    assert max(abs(tr[:,4])) <= CAP
    return tr, loop


def describe(job, tr, loop):
    n = loop.release
    data = np.asarray([r[1:] for r in loop.samples if r[0]>=n])
    row = [*job, *metrics(tr,n+loop.ramp+600)]
    if not len(data):
        return row + [np.nan]*(len(HEADER)-len(row)-2) + list(np.max(abs(tr[:,[1,3]]),axis=0))
    x,p,v,w,f,_,_,_,_,_,u0 = data[0]
    def first(mask):
        return next((5*i for i,yes in enumerate(mask) if yes), np.nan)
    def sample(i, col):
        return data[i,col] if len(data)>i else np.nan
    s = loop.sign
    return [*row, s*p,s*w,s*x,s*v,-s*u0,s*f,first(-s*data[:,7]>=CAP),
            first(-s*data[:,8]>=CAP),first(abs(data[:,4])<=1.4),
            -s*data[:4,9].mean(),-s*data[:20,9].mean(),s*sample(20,3),s*sample(20,1),
            np.count_nonzero(-s*data[:60,7]>=CAP), *np.max(abs(tr[:,[1,3]]),axis=0)]


def cases():
    for pack,pressure,seed in product(PACKS, (4,-4), SEEDS):
        for mode in MODES:
            yield pack,pressure,seed,mode,2000
        for duration in (500,1000,1500,2500,3000):
            yield pack,pressure,seed,'base',duration
        if pack=='Tattu':
            for weight in (6,8,10,18,22,26):
                yield pack,pressure,seed,'weight'+str(weight),2000


def validation():
    for pack,pressure,seed in product(PACKS, (4,-4), range(3800,3820)):
        for mode in ('base', 'instant', 'no_dead', 'no_extra', 'max_100', 'ramp50', 'ramp100', 'ramp200'):
            yield pack,pressure,seed,mode,2000
    for pack,pressure,seed,duration in product(PACKS, (4,-4), SEEDS, (1000,1500,3000)):
        yield pack,pressure,seed,'max_100',duration


def trial(job):
    tr, loop = run(job)
    return describe(job,tr,loop)


def write(name, jobs):
    ROOT.mkdir(exist_ok=True)
    with get_context('spawn').Pool(7) as pool, (ROOT/name).open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(HEADER)
        out.writerows(pool.imap(trial,jobs(),chunksize=4))


if __name__ == '__main__':
    write('experiments.csv', cases)
    write('validation.csv', validation)
