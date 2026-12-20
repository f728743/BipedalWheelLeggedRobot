"""Подбор одного параметра при фиксированном vel_gain=0.040."""
import argparse
import csv
import json
import time
from collections import defaultdict
from pathlib import Path
from statistics import median
import tune

OPTIONS = {'base': (.2,30), 'i18': (.18,30), 'i16': (.16,30),
           'i22': (.22,30), 'p28': (.2,28), 'p32': (.2,32)}
DIR = tune.ROOT / 'refine_logs'

def collect():
    results = defaultdict(list)
    for path in sorted(DIR.glob('*.csv')):
        label = path.stem.split('-')[0]
        if label not in OPTIONS or tune.score(path)[0] != .04:
            raise ValueError(path)
        results[label].append(tune.score(path)[1])
    return results

def next_test(data):
    for name in OPTIONS:
        if not data.get(name):
            return name
    for name in tune.rank(data):
        if all(r[0] for r in data[name]):
            return name if len(data[name]) < 3 else None
    return None

def report(data):
    for name in tune.rank(data):
        a = data[name]
        print(name, OPTIONS[name], sum(r[0] for r in a), '/', len(a),
              'RMS %.3f peak %.3f Iq %.3f' % (median(r[1] for r in a),
              max(r[2] for r in a), max(r[3] for r in a)))
    print('Next:', next_test(data))

def single(label):
    import odrive
    from odrive.utils import backup_config
    ki, kp = OPTIONS[label]
    board = odrive.find_any(serial_number=tune.S[0], timeout=4)
    tune.check(board, 1)
    ref = json.loads((tune.ROOT/'reference.json').read_text())
    actual = backup_config(board)
    if actual != ref:
        raise RuntimeError('config mismatch')
    DIR.mkdir(exist_ok=True)
    path = DIR / f'{label}-{time.time_ns()}.csv'
    path.with_suffix('.json').write_text(json.dumps(actual, indent=2))
    base = board.axis0.controller.input_pos
    try:
        with path.open('x', buffering=1) as f:
            writer = csv.writer(f)
            writer.writerow(tune.HEADER)
            tune.run(board, writer, [.04], base, ki=ki, kp=kp)
    finally:
        if backup_config(board) != ref:
            raise RuntimeError('restore failed')
    print(path, tune.score(path))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live-left-one', choices=list(OPTIONS)+['auto'])
    args = parser.parse_args()
    if args.live_left_one:
        label = args.live_left_one
        if label == 'auto':
            label = next_test(collect())
        if label:
            single(label)
    report(collect())
