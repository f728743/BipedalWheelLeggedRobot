"""Повторный анализ четырёх окон TI1 без подключения платы."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE))
from imu_compare import HEADER, ROW, inspect, require
from pulses import delta

WINDOWS = {'A': BASE/'usb/ti1-ab-20270102/I', 'B': BASE/'usb/ti1-spi-cold-20270102',
           'C': HERE/'I', 'D': HERE/'S'}


def check(label, folder):
    mode = 'I' if label in 'AC' else 'S'
    session = json.loads((folder/'session.json').read_text())
    require(session['commit'] == 'ba5b219' and session['mode'] == mode and not session['twai']
            and session['mini_power'] == (label in 'CD'), 'Условия '+label)
    raw = (folder/'run.bin').read_bytes()
    report = inspect(raw, mode)
    repeat = json.loads((folder/'repeat.json').read_text())
    require(repeat['equal'] and repeat['sha256'] == report['sha256']
            and json.loads(json.dumps(report)) == json.loads((folder/'report.json').read_text()),
            'Повтор или отчёт '+label)
    rows = list(ROW.iter_unpack(raw[HEADER.size:-4]))
    groups = report['groups']
    print(label, report['edges'], groups['all'], groups.get('actual_active'))
    print('Плотность', Counter(delta(r[3], s[3], s[0]-r[0]) for r, s in zip(rows, rows[1:])).most_common(4))
    # Разведочная проверка после просмотра событий. Короткие хвосты возможны у нормальных данных.
    for i, row in enumerate(rows):
        flags = row[14]
        reads = flags >> 13
        accepted = not flags & (8 | 64 | 128 | 256)
        if not reads or (reads == 1 and flags & 128):
            continue
        first = struct.pack('>6h', *row[15:21])
        last = struct.pack('>6h', *row[21:27])
        suffix = 12-len(first.rstrip(b'\xff'))
        if suffix >= 4 or (accepted and last.endswith(b'\xff'*4)):
            print(i, suffix, first.hex(), last.hex(), reads, accepted,
                  delta(row[3], row[13], row[12]-row[0]))


if __name__ == '__main__':
    for label, path in WINDOWS.items():
        check(label, path)
