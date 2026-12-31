"""Возврат после продолжительного давления около ±4 Н. Только модель 75°."""
import csv
from itertools import product
from math import copysign
from multiprocessing import get_context

from imu_age import TimedForce
from release import CAP, DT, PACKS, ROOT, SEEDS, body, Locked, gains, metrics, mix, neutral, np, plant, simulate

OUT = ROOT / 'return'


class Pressure(TimedForce):
    def __init__(self, pack, *args, **kwargs):
        super().__init__(pack, *args, **kwargs)
        self.body = body(pack)
        self.lean = .203 if pack == 'Tattu' else .203*.8
        self.score = self.hold_ticks = self.return_ticks = self.guard_ticks = 0
        self.active = False
        self.variant = 'return'

    def observe(self, p, v, w, cap):
        # Продолжительное давление может быть принято за смещение ЦМ.
        if not self.active or self.variant == 'adapt':
            super().observe(p, v, w, cap)

    def __call__(self, x, p, v, w, cap):
        previous_bias = self.bias
        usual = super().__call__(x, p, v, w, cap)
        x, v, p, w = self.x_hat, self.v_hat, self.pitch, self.rate
        self.score = min(36, self.score+1) if abs(self.force) > 1.4 else max(0, self.score-2)
        if not self.active:
            if self.score < 30:
                return usual
            self.active = True
            self.direction = copysign(1., self.force)
            self.target_lean = .11
            self.released = False

        self.bias = previous_bias
        # Один эпизод давления. Шум оценки при торможении не должен
        # повторно включать удержание до завершения возврата.
        if self.score < 24 and self.variant != 'unlatched':
            self.released = True
        if self.score >= 24 and not self.released:
            self.hold_ticks += 1
            self.target_lean = min(self.lean, self.target_lean+.5*DT)
            u = 10*(p+self.direction*self.target_lean) + 1.4*w + .3*v - self.direction*.197
        else:
            self.return_ticks += 1
            a,b,c,d = self.initial_gain if self.variant == 'slow' else self.return_gain
            u = -(a*x+b*p+c*v+d*w)
            # У границы наклона приоритет у восстановления угла.
            center = neutral(self.body, p, w) + 9*p + 1.4*w
            width = 9*self.lean
            if self.variant != 'free' and abs(u-center) > width:
                self.guard_ticks += 1
                u = center + copysign(width, u-center)
            if not self.score and abs(x)<.02 and abs(v)<.03:
                self.active = False
                if self.variant != 'adapt':
                    # Не склеиваем части блока с двух сторон паузы.
                    self.n = 0
                    self.sum_p = self.sum_diff = 0.
                    self.history.clear()

        limit = min(cap, .075+5*(abs(p)+self.trim_margin)+.9*abs(v)+.5*abs(w))
        cmd = max(-limit, min(limit, u))
        self.sum_u += cmd-usual
        return cmd


class ReturnLoop(Locked):
    controller = Pressure


def jobs():
    for pack, ms, seed, force in product(PACKS, range(500,3001,500), SEEDS, (4,-4)):
        for age in (0,5,10):
            yield pack, ms, seed, force, age, 'dual' if age else 'raw', 'return'
    for pack, seed, force in product(PACKS, range(3800,3820), (4,-4)):
        yield pack, 2000, seed, force, 0, 'raw', 'return'
    for pack, ms, seed, force in product(PACKS, (250,750,1250,1750,2250,2750), range(4100,4105), (4,-4)):
        for age in (0,5,10):
            yield pack, ms, seed, force, age, 'dual' if age else 'raw', 'return'
    for pack, seed, force in product(PACKS, SEEDS, (4,-4)):
        for age in (5,10):
            yield pack, 3000, seed, force, age, 'raw', 'return'
            if age == 10:
                yield pack, 3000, seed, force, age, 'raw', 'unlatched'
        for variant in ('slow','free','adapt'):
            yield pack, 3000, seed, force, 10, 'dual', variant


def trial(job):
    pack, ms, seed, force, age, mode, variant = job
    loop = ReturnLoop(pack, age//5, mode, 'new')
    c = loop.ctrl
    c.variant = variant
    ticks = ms//5
    tr = simulate(plant(pack,'nominal'), gains(pack)[14], mix, seed, CAP, angle=0,
                  force=force, ticks=ticks, controller=loop)
    cmd = np.abs(loop.commands)
    assert loop.local.used == 0 and cmd.max() <= CAP and np.isfinite(tr).all()
    assert abs(tr[:,4]).max() <= CAP
    at = ticks+200
    bad = np.flatnonzero((abs(tr[:,2])>1) | (abs(tr[:,1])>.1) | (abs(tr[:,3])>.05))
    settled = max(0, (bad[-1]+2-at)*5) if len(tr)==6000 and len(bad) and bad[-1]<5999 else np.nan
    return [*job, *metrics(tr,at+600), settled, *abs(tr[:,1:5]).max(axis=0),
            cmd.max(), np.count_nonzero(cmd>=CAP), c.hold_ticks, c.return_ticks, c.guard_ticks,
            int(c.active)]


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    with get_context('spawn').Pool(7) as pool, (OUT/'runs.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(('pack duration_ms seed pressure_N imu_ms mode variant result end_s tail_deg '
                      'tail_m tail_mps sat_fraction settled_ms peak_m peak_deg peak_mps peak_Nm '
                      'command_Nm saturated_ticks hold_ticks return_ticks guard_ticks active_end').split())
        for row in pool.imap(trial,jobs(),chunksize=4):
            out.writerow(row)
            f.flush()
