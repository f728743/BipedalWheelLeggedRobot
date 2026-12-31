"""Парные испытания фиксированной задержки IMU без подключения аппаратуры."""
import argparse
import csv
from itertools import product
from multiprocessing import get_context
from imu_age import Timed
from reserve_run import run
from return_trials import losses
from return_holdout import keys


def jobs():
    for age, mode, k in product(range(5), ('raw', 'align', 'input', 'state'), losses()):
        yield 'seven', age, mode, 2, k
    for age, mode, pack, seed in product(range(5), ('raw', 'state'), ('Tattu', 'Molicel'), range(3100, 3130)):
        yield 'loss', age, mode, 2, (pack, .096, 'push_loss_ms', 200, seed)
    for k, mode in product(keys(), ('raw', 'state')):
        yield 'pairs', 2, mode, 2, k


def extra_jobs():
    for age, k in product(range(5), losses()):
        yield 'seven', age, 'force', 2, k
    for age, mode, pack, seed in product((2, 1, 3, 4, 0), ('local', 'force', 'dual'),
                                         ('Tattu', 'Molicel'), range(3100, 3130)):
        yield 'loss', age, mode, 2, (pack, .096, 'push_loss_ms', 200, seed)
    for k in keys():
        yield 'pairs', 2, 'force', 2, k


def validation_jobs():
    scenarios = [
        (.096, 'rest', 0), (.096, 'push_loss_ms', 200), (.096, 'outage_ms', 500),
        (.3, 'offset_mm', 20), (.3, 'slope_deg', 1),
        (.2, 'push_N', 15), (.2, 'push_N', -15), (.3, 'push_N', 20), (.3, 'push_N', -20),
        (.3, 'pressure_N', 4), (.3, 'pressure_N', -4),
    ]
    for pack, (cap, event, value), seed in product(('Tattu', 'Molicel'), scenarios, range(3400, 3410)):
        k = pack, cap, event, value, seed
        for age, mode in product((1, 2), ('raw', 'local', 'dual')):
            yield 'new', age, mode, 2, k
        if event in ('push_N', 'push_loss_ms', 'pressure_N'):
            for lag, mode in product((1, 3), ('local', 'dual')):
                yield 'new', 2, mode, lag, k


def error_jobs():
    for group, age, mode, lag, k in validation_jobs():
        if mode == 'raw' and age == 2:
            for variant in ('dual_5ms', 'dual_15ms'):
                yield group, age, variant, lag, k


def trial(job):
    group, age, mode, lag, k = job
    assumed = {'dual_5ms': 1, 'dual_15ms': 3}
    variant = 'dual' if mode in assumed else mode
    ctrl = Timed(k[0], assumed.get(mode, age), variant, lag, sensor_age=age)
    row = run(k, lambda _: ctrl)
    return [group, 5*age, mode, 5*lag, ctrl.local.used, *row]


def write(name, cases):
    with open('force_encoder.csv') as f:
        header = next(csv.reader(f))
    with get_context('spawn').Pool(7) as pool, open(name, 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['group', 'imu_ms', 'mode', 'assumed_lag_ms', 'backup_ticks', *header])
        for i, row in enumerate(pool.imap(trial, cases, chunksize=4), 1):
            out.writerow(row)
            if i % 100 == 0:
                f.flush()
                print(i, flush=True)


runs = {'imu_age': jobs, 'imu_age_extra': extra_jobs,
        'imu_age_validation': validation_jobs, 'imu_age_error': error_jobs}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', choices=runs)
    name = parser.parse_args().only
    for target, cases in runs.items():
        if not name or name == target:
            write(target+'.csv', cases())
