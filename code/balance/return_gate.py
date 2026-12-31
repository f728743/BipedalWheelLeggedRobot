"""Выбор коэффициентов по оценке силы на входе в режим возврата."""
from multiprocessing import get_context
from itertools import chain
import csv
from return_run import Return
from reserve_run import read, run
from return_trials import jobs as trial_jobs
from settle import position_gain


class Gated(Return):
    def __init__(self, pack):
        super().__init__(pack, weight=18)
        self.strong = position_gain(pack, 26)
        self.standard = self.ctrl.fast
        self.activations = 0

    def __call__(self, x, p, v, w, cap):
        before = self.ctrl.returning
        u = super().__call__(x, p, v, w, cap)
        # Вход при |v| > 0,45, применение fast лишь при |v| < 0,35.
        if self.ctrl.returning and not before:
            strong = abs(self.ctrl.force) > 10
            self.ctrl.fast = self.strong if strong else self.standard
            self.activations += int(strong)
        return u


def trial(key):
    ctrl = Gated(key[0])
    row = run(key, lambda pack: ctrl)
    return [*row, ctrl.activations]


if __name__ == '__main__':
    base = read('force_encoder.csv')
    validation = [k for g,w,k in trial_jobs() if g == 'validation' and w == 26]
    keys = sorted(base, key=lambda k: (k[2] not in ('pressure_N', 'push_N'), k))
    with get_context('spawn').Pool(7) as pool, open('return_gate.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow([*next(iter(base.values())).keys(), 'activations'])
        for i, row in enumerate(pool.imap(trial, chain(validation, keys), chunksize=4), 1):
            out.writerow(row)
            if i % 600 == 0:
                f.flush()
                print(i, flush=True)
