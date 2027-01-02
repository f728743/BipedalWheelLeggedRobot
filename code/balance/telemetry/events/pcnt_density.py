"""Разбор плотности переключений RXD в TP1. Читает только файлы."""
from collections import Counter
import json
from itertools import groupby
from pathlib import Path

from pcnt_trial import order_for, measure, load
from analyze import FRAME, END, distribution, require
from pulses import PULSE, delta, unpack


def window(folder, mode, *, routing=False):
    info = measure(folder, mode)
    if routing:
        meta = load(folder/'session.json')
        require(mode == 'off' and meta['mini_power'] and meta['commit'] == '98b581f'
                and meta['period_us'] == 5000 and meta['i2c_hz'] == 400000 and
                meta['pcnt_gpio'] == 4 and meta['edge'] == 'falling' and meta['filter_ns'] == 500,
                'Несопоставимые условия TP1')
    data = b''.join((folder/name).read_bytes() for name in ('run.bin', 'events.bin', 'pulses.bin'))
    _, trace = unpack(data, mode)
    samples = list(PULSE.iter_unpack(trace))
    rows = list(FRAME.iter_unpack((folder/'run.bin').read_bytes()[:-END.size]))
    edges = [delta(a[3], b[3], b[0]-a[0]) for a,b in zip(samples, samples[1:])]
    require(None not in edges and sum(edges) == info['edges'], 'Проверить интервалы PCNT')
    # В обычном режиме тесная группа может пересечь границу двух тактов.
    # Три и более активных интервала подряд выделяем без знания CAN ID и отказов IMU.
    runs, starts = Counter(), []
    per_count = {}
    bins = {name:Counter() for name in ('quiet', 'short', 'long')}
    dense = Counter(active=0, failed_active=0, excluded=0, failed_excluded=0, quiet=0, failed_quiet=0)
    dense_runs = []
    for active, group in groupby(range(len(edges)), key=lambda i: bool(edges[i])):
        ticks = list(group)
        name = 'quiet'
        if active:
            runs[len(ticks)] += 1
            name = 'short' if len(ticks) <= 2 else 'long'
            if name == 'long':
                starts.append(ticks[0])
        counts = bins[name]
        selected = failed_selected = 0
        for i in ticks:
            p, row = samples[i], rows[i]
            a, b, c = p[3:6]
            counts['ticks'] += 1
            counts['edges'] += edges[i]
            failed = int(not row[73] & 1)
            counts['failed'] += failed
            same = per_count.setdefault(edges[i], Counter())
            same['ticks'] += 1
            same['failed'] += failed
            if p[0]-row[2] > 50 or p[2]-row[2] > 2050:
                kind = 'excluded'
            else:
                kind = 'active' if c != a else 'quiet'
            counts[kind] += 1
            counts['failed_'+kind] += failed
            if routing and edges[i] in (377, 378):
                dense[kind] += 1
                dense['failed_'+kind] += failed
                if kind == 'active':
                    selected += 1
                    failed_selected += failed
        if selected:
            dense_runs.append((selected, failed_selected))
    if routing:
        require(sum(n for n, _ in dense_runs) == dense['active'] and
                sum(f for _, f in dense_runs) == dense['failed_active'], 'Серии PCNT')
        return dict(folder=folder.name, fixed=info['fixed'], actual=info['actual'],
                    dense_fixed=dense, dense_runs=len(dense_runs),
                    runs_with_failures=sum(f > 0 for _, f in dense_runs),
                    last_tick_failed=not bool(rows[-1][73] & 1))
    # Отдельно проверяем переходы счётчика TWAI, в off он недоступен.
    updates = None
    if mode == 'listen':
        updates = []
        previous = 0
        for row in rows:
            if row[63] != previous:
                updates.append(dict(tick=row[1], increment=row[63]-previous))
            previous = row[63]
    failures = load(folder/'pulses.json')['failures']
    calls = Counter()
    for failure in failures:
        err = failure['wire']
        if err:
            calls[(err['register'], err['stage'], err['result'], err['expected'])] += 1
    # Дополнительная разбивка по одинаковому числу спадов за период.
    return dict(mode=mode, bus_updates=updates, per_count=dict(sorted(per_count.items())), runs=dict(sorted(runs.items())), long_start_gap_ticks=dict(Counter(
                    b-a for a,b in zip(starts, starts[1:]))), by_run=bins,
                last_tick_failed=not bool(rows[-1][73] & 1),
                wire=[dict(reg=r, stage=s, result=v, expected=n, count=count)
                      for (r,s,v,n),count in sorted(calls.items())],
                failed_read_us=distribution([f['read_us'] for f in failures]),
                mean_y_g=sum(row[67] for row in rows[:400])/(400*8192))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--routing', action='store_true', help='Только off, срез по 377–378 спадам за период')
    args = parser.parse_args()
    print(json.dumps([window(args.root/f'{i}-{m}', m, routing=args.routing)
                      for i,m in enumerate(order_for(args.root), 1) if not args.routing or m == 'off'], indent=2))
