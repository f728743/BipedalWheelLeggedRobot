"""Проверка порядка сообщений и близости ошибок к группам heartbeat в TC1."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from can_events import split, inspect_events
from analyze import FRAME, END, require, distribution


def groups(data):
    tl1, events, lost = split(data)
    summary = inspect_events(tl1, events, lost)
    require(not lost, 'Группы требуют полной записи без переполнения')
    rows = list(FRAME.iter_unpack(tl1[:-END.size]))
    series = []
    for rx, ident, i, dlc, flags, payload in events:
        if flags or dlc != 8 or ident not in (33, 65, 2017):
            continue
        if not series or rx-series[-1][-1][0] > 50000:
            series.append([])
        series[-1].append((rx, ident >> 5, i))
    changes = {i for i, row in enumerate(rows) if row[63] > (rows[i-1][63] if i else 0)}
    orders, with_errors, hits = Counter(), Counter(), set()
    for group in series:
        name = ','.join(str(node) for _, node, _ in group)
        orders[name] += 1
        nearby = changes.intersection(range(group[0][2]-1, group[-1][2]+2))
        if nearby:
            hits.update(nearby)
            with_errors[name] += 1
    # Для каждого такта ищем ближайшую метку до, во время или после чтения.
    from bisect import bisect_left
    times = [rx for group in series for rx, _, _ in group]
    good, bad = [], []
    if times:
        for row in rows:
            start, end = row[3:5]
            i = bisect_left(times, start)
            nearest = min(max(start-t, t-end, 0) for t in times[max(0, i-1):i+1])
            (good if row[73] & 1 else bad).append(nearest)
    return dict(groups=len(series), order=dict(orders), groups_near_bus_update=dict(with_errors),
                bus_update_rows=summary['bus_update_rows'], unmatched_bus_updates=len(changes-hits),
                valid_rx_gap_us=distribution(good), invalid_rx_gap_us=distribution(bad),
                valid_overlap=good.count(0), invalid_overlap=bad.count(0))


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    print(json.dumps(groups((folder/'run.bin').read_bytes()+(folder/'events.bin').read_bytes()), indent=2))
