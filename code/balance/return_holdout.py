"""Новые пары после выбора порога, включая промежуточный толчок и давление."""
import csv
from itertools import product
from multiprocessing import get_context
from force_run import Loop
from reserve_run import read, run
from return_gate import Gated


def keys():
    scenarios = [('push_N', 12, .2), ('push_N', 15, .2), ('push_N', 20, .3),
                 ('pressure_N', 4, .3), ('pressure_N', 6, .5)]
    for pack, (event, level, cap), sign, seed in product(
            ('Tattu', 'Molicel'), scenarios, (-1, 1), range(3200, 3230)):
        yield pack, cap, event, level*sign, seed


def pair(k):
    return [run(k, factory) for factory in (Loop, Gated)]


if __name__ == '__main__':
    header = next(iter(read('force_encoder.csv').values())).keys()
    with get_context('spawn').Pool(6) as pool, open('return_holdout.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['variant', *header])
        for old, new in pool.imap(pair, keys(), chunksize=3):
            out.writerow(['force', *old])
            out.writerow(['gated', *new])
