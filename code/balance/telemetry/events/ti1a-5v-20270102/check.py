"""Сверка автономной серии TI1A с контролем TI1F и старыми записями в IDLE."""
from collections import Counter
from itertools import groupby
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(BASE))
from imu_compare import HEADER, ROW, inspect, require
from pulses import delta


def check(folder, mode, commit, powered):
    session = json.loads((folder/'session.json').read_text())
    require(session['commit'] == commit and session['mode'] == mode
            and not session['twai'] and session['mini_power'] == powered
            and session.get('offline', False) == (commit != 'ba5b219'), 'Условия')
    raw = (folder/'run.bin').read_bytes()
    report = inspect(raw, mode)
    repeat = json.loads((folder/'repeat.json').read_text())
    require(repeat['equal'] and repeat['sha256'] == report['sha256'] and
            json.loads((folder/'report.json').read_text()) == json.loads(json.dumps(report)),
            'Повтор или отчёт')
    print(folder.parent.name, mode)
    print({k:report[k] for k in ('edges','late','missing','excluded_periods','mean_us','peak_us')})
    for key, group in report['groups'].items():
        if key == 'all' or key.endswith('_active') or group['failed']:
            print(key, group)
    rows = list(ROW.iter_unpack(raw[HEADER.size:-4]))
    density = [delta(a[3], b[3], b[0]-a[0]) for a, b in zip(rows, rows[1:])]
    print('Плотность', Counter(density).most_common(6))
    print('Спады за полные 400 мс', Counter(sum(density[i:i+80]) for i in range(0, len(density)-79, 80)))
    active = [i for i, d in enumerate(density) if d]
    if active:
        print('Первый и последний интервалы со спадами', active[0], active[-1])
    invalid = 8 | 64 | 128 | 256
    runs = [list(g) for failed, g in groupby(range(len(rows)), key=lambda i: bool(rows[i][14] & invalid))
            if failed]
    print('Серии отказов по длине', Counter(map(len, runs)), 'Первые такты самых длинных',
          [g[0] for g in runs if len(g) == max(map(len, runs))][:5])
    print('Флаги отклонённых измерений', Counter(r[14] & 8191 for r in rows if r[14] & invalid))
    first, accepted = [], []
    for tick,r in enumerate(rows):
        flags = r[14]
        reads = flags >> 13
        if reads and not (reads == 1 and flags & 128) and struct.pack('>6h', *r[15:21]).endswith(b'\xff'*4):
            first.append((tick, delta(r[3], r[13], r[12]-r[0])))
        if not flags & (8|64|128|256) and struct.pack('>6h', *r[21:27]).endswith(b'\xff'*4):
            accepted.append(tick)
    print('FF', len(first), first[:12], len(accepted), accepted[:12])
    print('FF со спадами в первой попытке', sum(bool(d) for _, d in first),
          'из них тактов с отказом', sum(bool(rows[i][14] & invalid) for i, d in first if d))
    print('Wire', Counter((r[7], r[8], r[9]) for r in rows if r[8]))
    print('Нет пары', sum(bool(r[14] & 256) for r in rows))
    return HEADER.unpack_from(raw)[4]


def check_mini():
    pair = BASE.parents[1]/'drive_audit/iq/pair-20270102-193627'
    for node, serial in [(1, '385935803235'), (2, '346437783235')]:
        before = json.loads((pair/f'before-{node}.json').read_text())
        after = json.loads((pair/f'after-{node}.json').read_text())
        require(before == after and len(before) == 307, 'Настройки Mini')
        d = json.loads((HERE/f'initial-{node}.json').read_text())
        require(d['serial'] == serial and [a['node'] for a in d['axes']] == [node, 63]
                and all(a['state'] == 1 and not any(a['errors']) and a['period'] == 100
                        for a in d['axes']), 'IDLE до записи')


if __name__ == '__main__':
    check_mini()
    print('IDLE подтверждён только перед записью. После записи тайм-аут USB, см. final-check.md.')
    for root, commit, powered in [(BASE/'events/ti1-dc-20270102', 'ba5b219', True),
                                  (BASE/'usb/ti1f-5v-20270102', 'b5a5de5', False),
                                  (HERE/'logs', '5d88391', True)]:
        start, end = [check(root/m, m, commit, powered) for m in 'SI']
        if commit != 'ba5b219':
            require(end-start >= 32000000, 'Порядок окон')
            print('Интервал между началами окон, мкс', end-start)
