"""Сопоставление пассивных окон TI1 до и после переноса питания IMU."""
from collections import Counter
import json
import math
import statistics
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE))
from imu_compare import HEADER, ROW, inspect, require


def summary(folder, mode, offline):
    session = json.loads((folder/'session.json').read_text())
    require(session['commit'] == ('b5a5de5' if offline else 'ba5b219')
            and session['mode'] == mode and not session['mini_power'] and not session['twai']
            and session.get('offline', False) == offline, 'Условия серии')
    raw = (folder/'run.bin').read_bytes()
    report = inspect(raw, mode)
    repeat = json.loads((folder/'repeat.json').read_text())
    require(repeat['equal'] and repeat['sha256'] == report['sha256']
            and json.loads(json.dumps(report)) == json.loads((folder/'report.json').read_text()),
            'Повтор или отчёт')
    rows = list(ROW.iter_unpack(raw[HEADER.size:-4]))
    first, accepted, y = [], [], []
    for i, row in enumerate(rows):
        flags = row[14]
        reads = flags >> 13
        if reads and not (reads == 1 and flags & 128):
            if struct.pack('>6h', *row[15:21]).endswith(b'\xff'*4):
                first.append(i)
        if not flags & (8 | 64 | 128 | 256):
            if struct.pack('>6h', *row[21:27]).endswith(b'\xff'*4):
                accepted.append(i)
            if i < 400:
                y.append(row[22]/8192)
    samples = [r[21:27] for r in rows if not r[14] & (8 | 64 | 128 | 256)]
    if samples:
        norms = [math.sqrt(sum(v*v for v in sample[:3]))/8192 for sample in samples]
        print('Уникальных пакетов', len(set(samples)), 'Средний модуль, g', round(statistics.mean(norms), 4))
    print(folder.name, mode, report['groups']['all'])
    print({k: report[k] for k in ('edges', 'missing', 'excluded_periods', 'late', 'mean_us', 'peak_us')})
    print('Чтений', Counter(r[14] >> 13 for r in rows), 'FF', first, accepted,
          'Y, g', round(sum(y)/len(y), 4) if y else None)
    print('Сдвиг и крупное расхождение', sum(bool(e['shift_indices']) and e['large'] for e in report['events']))
    return HEADER.unpack_from(raw)[4]


if __name__ == '__main__':
    summary(BASE/'usb/ti1-spi-cold-20270102', 'S', False)
    summary(BASE/'usb/ti1-ab-20270102/I', 'I', False)
    start = summary(HERE/'S', 'S', True)
    end = summary(HERE/'I', 'I', True)
    require(end >= start+32000000, 'Порядок окон')
    print('Интервал между началами окон, мкс', end-start)
