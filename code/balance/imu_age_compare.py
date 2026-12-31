"""Сверка с предыдущим опытом и сравнение переходов по отдельным ключам."""
import csv
from collections import defaultdict
from compare import stats
from reserve_compare import passed
from replay import key
from imu_age_run import runs


def read_log(path, cases):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    log = {(r['group'], int(r['imu_ms'])//5, r['mode'], int(r['assumed_lag_ms'])//5, key(r)): r
           for r in rows}
    expected = list(cases())
    assert len(rows) == len(log) == len(expected) and log.keys() == set(expected)
    for (_, age, _, lag, _), row in log.items():
        assert int(row['imu_ms']) == age*5 and int(row['assumed_lag_ms']) == lag*5
        assert float(row['command_margin_Nm']) >= 0 and float(row['margin_Nm']) >= 0
    return log


def verify(log):
    with open('return_delay.csv') as f:
        ref = {(int(r['delay_ms'])//5, key(r)): r for r in csv.DictReader(f) if r['imu']=='both'}
    for (group, age, mode, lag, k), row in log.items():
        if group in ('seven', 'loss') and (mode == 'raw' or age == 0):
            old = ref[age, k]
            assert all(row[field] == old[field] for field in old if field not in ('imu','delay_ms')), (mode,k)
        if group in ('seven', 'pairs'):
            assert int(row['backup_ticks']) == 0


def compare(log):
    groups = defaultdict(list)
    for (group, age, mode, lag, k), new in log.items():
        if mode == 'raw':
            continue
        base = log[group, age, 'raw', 2, k]
        labels = ['all', k[0]]
        if group not in ('seven', 'loss'):
            labels.extend((k[2], f'{k[0]} {k[2]} {abs(k[3]):g}'))
            if k[2] == 'push_N' or (group == 'pairs' and k[2] == 'pressure_N'):
                labels.append(f'{k[2]} {abs(k[3]):g}')
        if group == 'new' and k[2] in ('push_loss_ms', 'push_N', 'pressure_N'):
            labels.append('lag subset')
        for label in labels:
            groups[group, age*5, mode, lag*5, label].append((base, new))
    with open('imu_age_summary.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(('group imu_ms mode assumed_lag_ms subset trials raw_pass pass gained lost '
                      'raw_cut cutoff avoided added raw_relative relative').split())
        for label, pairs in sorted(groups.items()):
            raw, candidate = zip(*pairs)
            out.writerow([*label, *stats(pairs), sum(map(passed, raw)), sum(map(passed, candidate))])


def load():
    data = {}
    for name, cases in runs.items():
        batch = read_log(name+'.csv', cases)
        assert not data.keys() & batch.keys()
        data.update(batch)
    verify(data)
    return data


if __name__ == '__main__':
    data = load()
    compare(data)
    print('Проверено запусков', len(data))
