"""Возврат после быстрого движения. Вариант только для модели с энкодером."""
import csv
from functools import partial
from multiprocessing import get_context
from force_run import Loop
from reserve_run import read, run
from settle import position_gain


class Return(Loop):
    def __init__(self, pack, weight=26):
        super().__init__(pack)
        self.ctrl.fast = position_gain(pack, weight)


def grid():
    base = read('force_encoder.csv')
    keys = sorted(base, key=lambda k: (k[2] != 'push_N', k))
    with get_context('spawn').Pool(7) as pool, open('return_encoder.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(next(iter(base.values())).keys())
        for i, row in enumerate(pool.imap(partial(run, factory=Return), keys, chunksize=4), 1):
            out.writerow(row)
            if i % 360 == 0:
                f.flush()
                print(i, row[:4], flush=True)


if __name__ == '__main__':
    grid()
