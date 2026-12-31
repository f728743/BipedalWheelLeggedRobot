"""Два критерия баланса, потери прежних успехов и новые отсечки."""
import csv
from collections import defaultdict
from compare import events, limits, packs, read
from force_pilot import losses as outages
from replay import key
from reserve_compare import passed
from settle_compare import summary
from return_trials import losses, jobs as trial_jobs
from return_delay import jobs as delay_jobs
from return_holdout import keys as holdout_keys


def read_extra(path, lookup, jobs):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    log = {lookup(r): r for r in rows}
    assert len(rows) == len(log) and set(log) == set(jobs())
    return log


def compare():
    old, fixed, gated = map(read, ['force_encoder.csv', 'return_encoder.csv', 'return_gate.csv'])
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected) == 10440 and old.keys() == fixed.keys() == expected
    seven = losses()
    fields = old[seven[0]].keys()
    trials = read_extra('return_trials.csv', lambda r: (r['group'], int(r['weight']), key(r)), trial_jobs)
    assert len(trials) == 1009
    validation = {k: row for (group, w, k), row in trials.items() if group == 'validation' and w == 18}
    assert len(validation) == 480 and gated.keys() == expected | validation.keys()
    for k in seven:
        for weight, reference in [(18, old), (26, fixed)]:
            assert all(trials['pilot', weight, k][f] == reference[k][f] for f in fields)
        assert gated[k]['result'] == 'pass'
    assert all(passed(gated[k]) for k in outages())
    def check_pair(k, row, candidate):
        assert row['eq_deg'] == candidate['eq_deg'], k
        if passed(row):
            assert passed(candidate), k
        if row['result'] == 'pass':
            assert candidate['result'] == 'pass', k
        if candidate['result'] == 'cutoff':
            assert row['result'] == 'cutoff', k
        if k[2] != 'push_N':
            assert all(row[field] == candidate[field] for field in fields), k

    for reference in (old, validation):
        for k, row in reference.items():
            check_pair(k, row, gated[k])

    def holdout_jobs():
        for k in holdout_keys():
            for name in ('force', 'gated'):
                yield name, k

    holdout = read_extra('return_holdout.csv', lambda r: (r['variant'], key(r)), holdout_jobs)
    assert len(holdout) == 1200
    for k in holdout_keys():
        check_pair(k, holdout['force', k], holdout['gated', k])

    with open('return_compare.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(('variant group trials old_pass new_pass gained lost old_cut new_cut avoided added '
                      'old_relative new_relative relative_gained relative_lost changed').split())
        for version, log in [('fixed', fixed), ('gated', gated)]:
            groups = defaultdict(list)
            for k, row in old.items():
                assert row['eq_deg'] == log[k]['eq_deg']
                for name in ('all', k[0], k[2], f'{k[0]} {k[2]}'):
                    groups[name].append((row, log[k]))
            groups['seven'] = [(old[k], log[k]) for k in seven]
            if version == 'gated':
                for k in holdout_keys():
                    pair = holdout['force', k], holdout['gated', k]
                    for label in ('all', k[0], k[2], f'{k[2]} {abs(k[3])}'):
                        groups['holdout '+label].append(pair)
            for k, row in validation.items():
                pair = row, trials['validation', 26, k] if version == 'fixed' else log[k]
                for label in ('all', k[0], 'forward' if k[3] > 0 else 'backward'):
                    groups['validation '+label].append(pair)
            for label, pairs in groups.items():
                changed = sum(any(a[field] != b[field] for field in fields) for a,b in pairs)
                result = [version, label, *summary(pairs)[:13], changed]
                out.writerow(result)
                if label in ('all', 'seven', 'validation all', 'holdout all', 'pressure_N', 'push_N'):
                    print(*result)

    delay = read_extra('return_delay.csv', lambda r: (r['imu'], int(r['delay_ms'])//5, key(r)), delay_jobs)
    assert len(delay) == 705
    by_delay = defaultdict(list)
    for (mode, age, k), r in delay.items():
        assert int(r['delay_ms']) == age*5
        if not age:
            if k in seven:
                ref = old[k] if mode == 'baseline' else gated[k]
            else:
                ref = delay['both', 0, k]
            assert all(r[field] == ref[field] for field in fields)
        by_delay[k[2], mode, age*5].append(r)
    with open('return_delay_summary.csv', 'w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['event', 'imu', 'delay_ms', 'trials', 'pass', 'cutoff'])
        for group, records in sorted(by_delay.items()):
            out.writerow([*group, len(records), sum(r['result']=='pass' for r in records),
                          sum(r['result']=='cutoff' for r in records)])


if __name__ == '__main__':
    compare()
