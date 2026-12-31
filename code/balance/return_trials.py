"""Подбор на семи потерях и независимая проверка на новых толчках обоих знаков."""
import csv
from functools import partial
from itertools import product
from multiprocessing import get_context

from reserve_compare import passed
from reserve_run import read, run
from return_run import Return


def losses():
    previous = read('encoder_observer.csv')
    force = read('force_encoder.csv')
    keys = [k for k in previous if passed(previous[k]) and not passed(force[k])]
    assert len(keys) == 7
    assert all(k[0] == 'Tattu' and k[2] == 'push_N' and force[k]['result'] == 'speed' for k in keys)
    return keys


def jobs():
    for key in losses():
        for weight in range(18, 31, 2):
            yield 'pilot', weight, key
    cases = [(.2, 15), (.3, 20), (.4, 20), (.5, 20)]
    for pack, (cap, force), sign, seed in product(('Tattu', 'Molicel'), cases, (-1, 1), range(3000, 3030)):
        for weight in (18, 26):
            yield 'validation', weight, (pack, cap, 'push_N', sign*force, seed)


def trial(job):
    group, weight, key = job
    return [group, weight, *run(key, partial(Return, weight=weight))]


if __name__ == '__main__':
    header = next(iter(read('force_encoder.csv').values())).keys()
    with get_context('spawn').Pool(3) as pool, open('return_trials.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['group', 'weight', *header])
        out.writerows(pool.imap(trial, jobs(), chunksize=4))
