"""Сверка парных запусков с журналом b1ddb57 и проверка прежних допусков."""
import csv
from collections import defaultdict
from statistics import median

from pressure_return import OUT, ROOT, CAP, jobs, trial


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def report():
    rows = read(OUT/'runs.csv')
    keys = list(jobs())
    assert len(rows) == len(keys) == len(set(keys)) == 1400
    groups = defaultdict(list)
    paired = {}
    for i, (job, row) in enumerate(zip(keys, rows)):
        pack, ms, seed, force, age, mode, variant = job
        assert list(map(str, job)) == list(row.values())[:7]
        if i%101 == 0:
            assert list(map(str, trial(job))) == list(row.values())
        assert 0 <= float(row['peak_Nm']) <= CAP and 0 <= float(row['command_Nm']) <= CAP
        result = row['result']
        if float(row['peak_deg']) >= 30:
            assert result == 'cutoff'
        else:
            assert float(row['end_s']) == 30
            passed = (float(row['tail_deg']) <= 1 and float(row['tail_m']) <= .1
                      and float(row['tail_mps']) <= .05)
            assert passed == (result == 'pass') == (float(row['settled_ms']) <= 3000)
        if variant == 'return' and (not age or mode == 'dual'):
            assert result == 'pass' and row['active_end'] == '0', job
            assert int(row['hold_ticks']) and int(row['return_ticks'])
            if age == 0 and seed < 4000 and ms >= 1000:
                paired[pack, ms, seed, force] = row
        groups[pack, seed//100*100, ms, age, mode, variant].append(row)

    for variant in ('base','relax'):
        old = {(r['pack'], int(r['duration_ms']), int(r['seed']), int(r['pressure_N'])): r
               for r in read(ROOT/'limit.csv') if r['mode'] == variant}
        assert old.keys() == paired.keys() and len(old) == 280
        for key, row in old.items():
            pack, ms, seed, force = key
            groups[pack, seed//100*100, ms, 0, 'raw', variant].append(row)

    with (OUT/'summary.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(('pack first_seed duration_ms imu_ms mode variant runs pass cutoff '
                      'median_peak_m max_peak_m max_peak_mps max_settled_ms').split())
        for key, group in sorted(groups.items()):
            peaks = [float(r['peak_m']) for r in group]
            out.writerow([*key, len(group), sum(r['result']=='pass' for r in group),
                          sum(r['result']=='cutoff' for r in group), median(peaks), max(peaks),
                          max(float(r['peak_mps']) for r in group),
                          max(int(r['settled_ms']) for r in group)
                          if all(r.get('settled_ms','nan')!='nan' for r in group) else ''])


if __name__ == '__main__':
    report()
    print('Проверено 1400 запусков и 280 пар с каждым из двух прежних вариантов')
