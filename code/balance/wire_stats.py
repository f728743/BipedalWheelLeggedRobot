"""Проверка журналов wire_read.py. Время в микросекундах."""
import csv
import sys
from collections import Counter
from statistics import mean

for path in sys.argv[1:]:
    with open(path) as src:
        rows = [list(map(int, row.values())) for row in csv.DictReader(src)]
    assert [r[0] for r in rows] == list(range(10000))
    late, cost, status, flags = list(zip(*rows))[7:]
    periods = [5000 + b - a for a, b in zip(late, late[1:])]
    print(path, 'flags', Counter(flags), 'status', Counter(status))
    print('cost mean/p99/max', mean(cost), sorted(cost)[9899], max(cost),
          'period min/max', min(periods), max(periods),
          'misses', sum(t+c > 5000 for t,c in zip(late,cost)))
    valid = [r[1:7] for r in rows if not r[-1]]
    if valid:
        for name, axis in zip('ax ay az gx gy gz'.split(), zip(*valid)):
            print(name, min(axis), round(mean(axis),2), max(axis))
