"""Возраст IMU, потеря выборок и повторное давление в MuJoCo при 75°."""
import csv
from itertools import product
from multiprocessing import get_context

from knee75_run import OUT, Locked, PACKS, SEEDS, gains, plant
from pressure_return import ReturnLoop
from release import CAP, metrics, mix, np, simulate

ROOT = OUT/'timing'
# Фактическая и принятая задержки в тактах, затем число потерянных отсчётов.
CASES = dict(now=(0,0,0), d5=(1,1,0), d10=(2,2,0), d15=(3,3,0), d20=(4,4,0),
             early=(2,1,0), late=(2,3,0), jitter=(2,2,0), buffer=(2,3,0),
             miss1=(2,2,1), miss2=(2,2,2), miss4=(2,2,4), miss8=(2,2,8),
             stop=(2,2,4))
HEADER = ('pack event level seed case result end_s tail_deg tail_m tail_mps sat_fraction '
          'peak_deg peak_m peak_mps peak_Nm command_peak_Nm command_sat_ticks '
          'max_age_ms repeats skipped stop_tick nonzero_after_stop second_active').split()


class Channel:
    """Доступен только самый новый доставленный отсчёт или отсчёт к сроку."""
    def __init__(self, case, seed, loss_at):
        delay, _, self.loss = CASES[case]
        self.loss_at = loss_at
        self.buffer = case == 'buffer'
        self.delays = None
        if case in ('jitter','buffer'):
            self.delays = np.random.default_rng([seed,75]).integers(1,4,6000)
        self.delay = delay
        self.pending = {}
        self.tick = self.index = -1
        self.repeats = self.skipped = self.max_age = 0

    def append(self, sample):
        self.tick += 1
        n = self.tick
        if not n:
            self.value = sample  # Первое измерение при старте из покоя, как в Timed.
            self.index = 0
        delay = self.delay if self.delays is None else int(self.delays[n])
        if not self.loss_at <= n+delay < self.loss_at+self.loss:
            # При совпадении сроков остаётся более новая выборка.
            due = n+3 if self.buffer else n+delay
            self.pending[due] = (n, sample)
        i, value = self.pending.pop(n, (-1, None))
        if i > self.index:
            self.skipped += i-self.index-1
            self.index, self.value = i, value
        elif n:
            self.repeats += 1
        self.max_age = max(self.max_age, n-self.index)

    def __getitem__(self, key):
        assert key == 0
        return self.value


class Guard:
    """Опыт с запретом новых команд до перезапуска, очередь доставки сохраняется."""
    def __init__(self, loop, enabled):
        self.loop = loop
        self.receive = loop.receive
        self.enabled = enabled
        self.stop = -1

    def __call__(self, *args):
        imu = self.loop.imu
        if self.stop < 0:
            cmd = self.loop(*args)
            if not self.enabled or imu.tick-imu.index <= 2:
                return cmd
            self.stop = imu.tick
            self.loop.commands[-1] = 0.
        else:
            self.loop.commands.append(0.)
        return 0.


def jobs():
    for pack, seed in product(PACKS, SEEDS):
        for event, levels in [('start',(0,5,-5)), ('force',(4,-4))]:
            for level, case in product(levels, CASES):
                yield pack, event, level, seed, case
        for sign, case in product((4,-4), ('same','opposite')):
            yield pack, 'repeat', sign, seed, case


def run(job):
    pack, event, level, seed, case = job
    timing = 'd10' if event == 'repeat' else case
    age = CASES[timing][1]
    pressure = event != 'start'
    cls = ReturnLoop if pressure else Locked
    loop = cls(pack, age, 'dual' if age else 'raw', 'new')
    loop.imu = Channel(timing, seed, 600 if pressure else 10)
    guard = Guard(loop, timing == 'stop')
    second = (700,100,level if case=='same' else -level) if event=='repeat' else None
    active = -1
    def observe(n, *args):
        nonlocal active
        if n == 700:
            active = int(loop.ctrl.active and loop.ctrl.released)
    tr = simulate(plant(pack,'nominal'), gains(pack)[14], mix, seed, CAP,
                  angle=0 if pressure else level, force=level if pressure else 0,
                  ticks=400 if pressure else 0, controller=guard, second=second,
                  observe=observe if second else None)
    cmd = np.abs(loop.commands)
    assert loop.local.used == 0 and len(cmd) == len(tr)
    assert np.isfinite(tr).all() and cmd.max() <= CAP and abs(tr[:,4]).max() <= CAP
    if guard.stop >= 0:
        assert not cmd[guard.stop:].any() and not tr[guard.stop+3:,4].any()
    return tr, cmd, guard, active


def trial(job):
    tr, cmd, guard, active = run(job)
    imu = guard.loop.imu
    start = dict(start=600, force=1200, repeat=1400)[job[1]]
    residual = np.count_nonzero(tr[guard.stop:,4]) if guard.stop >= 0 else 0
    return [*job, *metrics(tr,start), *abs(tr[:,[2,1,3,4]]).max(axis=0),
            cmd.max(), np.count_nonzero(cmd>=CAP), 5*imu.max_age, imu.repeats,
            imu.skipped, guard.stop, residual, active]


if __name__ == '__main__':
    ROOT.mkdir(exist_ok=True)
    with get_context('spawn').Pool(7) as pool, (ROOT/'runs.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(HEADER)
        out.writerows(pool.imap(trial,jobs(),chunksize=4))
