"""Задержка измерений угла и угловой скорости в модели с энкодером."""
import csv
from collections import deque
from itertools import product
from multiprocessing import get_context
from balance import DT
from reserve_run import read, run
from return_gate import Gated
from return_run import Return
from return_trials import losses


class Delayed:
    def __init__(self, pack, age, mode):
        self.loop = Return(pack, 18) if mode == 'baseline' else Gated(pack)
        self.local_only = mode == 'local'
        self.horizon = age*DT if mode == 'predict' else 0
        self.samples = deque(maxlen=age+1)

    @property
    def angle(self):
        return self.loop.angle

    def __call__(self, x, p, v, w, cap):
        # До заполнения очереди удерживаем первую пару измерений.
        self.samples.append((p+self.horizon*w, w))
        if not self.local_only:
            p, w = self.samples[0]
        return self.loop(x, p, v, w, cap)

    def receive(self, n, fresh, held, p, w, cap):
        p, w = self.samples[0]
        return self.loop.receive(n, fresh, held, p, w, cap)


def jobs():
    for k, age, mode in product(losses(), range(5), ('both', 'baseline', 'predict')):
        yield mode, age, k
    for pack, seed, mode, age in product(('Tattu', 'Molicel'), range(3100, 3130),
                                         ('local', 'both'), range(5)):
        yield mode, age, (pack, .096, 'push_loss_ms', 200, seed)


def trial(job):
    mode, age, key = job
    ctrl = Delayed(key[0], age, mode)
    row = run(key, lambda pack: ctrl)
    used = ctrl.loop.local.used
    if key[2] == 'push_N':
        assert not used
    elif not used:
        # При большой общей задержке возможна отсечка ещё до включения резерва.
        assert row[5] == 'cutoff' and row[6] <= 1.01, (job, row[5:7])
    return [mode, age*5, used, *row]


if __name__ == '__main__':
    header = next(iter(read('force_encoder.csv').values())).keys()
    with get_context('spawn').Pool(3) as pool, open('return_delay.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['imu', 'delay_ms', 'backup_ticks', *header])
        out.writerows(pool.imap(trial, jobs(), chunksize=4))
