"""Проверка гипотезы о вкладе удержания позиции при длительном давлении."""
import csv
from itertools import product
from multiprocessing import get_context
from math import copysign
from imu_age import TimedForce
from release import ROOT, PACKS, SEEDS, CAP, DT, Locked, plant, gains, simulate, mix, metrics, np


class Limited(TimedForce):
    def estimate(self, x, p, v, w):
        pos, speed = super().estimate(x,p,v,w)
        # Ограничиваем только позицию на входе регулятора. История измерений сохранена.
        self.score = min(36, self.score+1) if abs(self.force)>1.4 else max(0,self.score-2)
        if self.score >= 30:
            self.active = True
        if self.active:
            if self.score < 24:
                self.bound += self.growth*DT
            if abs(pos) > self.bound:
                self.limited += 1
                pos = copysign(self.bound, pos)
            if self.score == 0 and abs(pos)<.03 and abs(speed)<.05:
                self.active = False
                self.bound = .30
        return pos, speed


class Test(Locked):
    controller = Limited

    def __init__(self, pack, growth):
        # Алгоритму не передаются знак, величина и длительность внешней силы.
        super().__init__(pack, 0, 'raw', 'new')
        self.ctrl.bound, self.ctrl.growth = .30, growth
        self.ctrl.active = False
        self.ctrl.score = self.ctrl.limited = 0


def jobs():
    for pack, duration, seed, force in product(PACKS, (1000,1500,2000,2500,3000), SEEDS, (4,-4)):
        for mode in ('base','clip','relax'):
            yield pack, duration, seed, force, mode
    for pack, seed, force, mode in product(PACKS, range(3800,3820), (4,-4), ('base','relax')):
        yield pack, 2000, seed, force, mode


def trial(job):
    pack, duration, seed, force, mode = job
    ticks = duration//5
    loop = (Locked(pack,0,'raw','new') if mode=='base' else Test(pack, 0. if mode=='clip' else 1.))
    tr = simulate(plant(pack,'nominal'),gains(pack)[14],mix,seed,CAP,angle=0,force=force,
                  ticks=ticks,controller=loop)
    assert loop.local.used == 0 and max(map(abs,loop.commands))<=CAP
    at = ticks+200
    return [*job,*metrics(tr,at+600),abs(tr[at-1,2]) if len(tr)>=at else np.nan,
            max(abs(tr[:,1])),max(abs(tr[:,3])),getattr(loop.ctrl,'limited',0)]


if __name__ == '__main__':
    ROOT.mkdir(exist_ok=True)
    with get_context('spawn').Pool(7) as pool, (ROOT/'limit.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(('pack duration_ms seed pressure_N mode result end_s tail_deg tail_m tail_mps '
                      'sat_fraction release_abs_deg peak_m peak_mps limited_ticks').split())
        out.writerows(pool.imap(trial,jobs(),chunksize=4))
