"""Проверка TL1 при отсутствии кадров приводов, без обращения к последовательному порту."""
import collections
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze import analyze, distribution, require, FRAME, SLOTS, PERIOD
from timing import baseline_report, TRACE


def inspect(data):
    report = analyze(data)
    require(not report['synthetic'] and report['saved'] == SLOTS, 'Нужна полная запись с платы')
    require(report['faults'] == report['first'] == 768 and report['inputs_ok'] == 0,
            'Ожидалось только отсутствие heartbeat и энкодеров')
    require(not any(s['received'] for s in report['sources'].values()), 'Получены данные CAN')
    require(report['pitch_checked'] == 6000 and not report['invalid_imu'], 'Проверить фильтр и IMU')
    rows = [FRAME.unpack_from(data, i*FRAME.size) for i in range(SLOTS)]
    require(all(row[-3] == (768 if i >= 60 else 0) for i, row in enumerate(rows)),
            'Неверный момент блокировки')
    angles = [math.degrees(row[8]) for row in rows[400:]]
    return dict(first_tick=60, detection_us=report['first_us']-rows[0][2],
                margin_us=PERIOD-report['peak_us'],
                bursts=dict(collections.Counter(row[-7] >> 13 for row in rows)),
                pitch_min_deg=min(angles), pitch_max_deg=max(angles),
                pitch_std_deg=statistics.pstdev(angles),
                pitch_change_deg=statistics.mean(angles[-1000:])-statistics.mean(angles[:1000]))


def compare_usb(root):
    # Отдельная проверка в условиях заведомо отсутствующих приводов.
    a, b = root/'baseline', root/'blocks'
    records = []
    for path in (a, b):
        data = (path/'run.bin').read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require((path/'verify.txt').read_text().strip() == 'D OK '+digest, 'Сверка повторной выгрузки')
        records.append(data)
    baseline, logged = records
    meta = [json.loads((path/'session.json').read_text()) for path in (a, b)]
    require([m['profile'] for m in meta] == ['TB1', 'TL1'], 'Профили')
    for key in ('serial', 'commit', 'period_us', 'i2c_hz', 'can_bps', 'knee_deg'):
        require(meta[0][key] == meta[1][key], key)
    report = baseline_report(baseline)
    require(not report['synthetic'] and report['saved'] == SLOTS
            and report['faults'] == report['first'] == 768, 'Проверить условия контроля')
    result = inspect(logged)
    # Отсчёт завершения TL1 находится в следующей строке.
    control = list(TRACE.iter_unpack(baseline[:SLOTS*TRACE.size]))[400:-1]
    full = []
    for i in range(400, SLOTS-1):
        row = FRAME.unpack_from(logged, i*FRAME.size)
        end = FRAME.unpack_from(logged, (i+1)*FRAME.size)[9]
        full.append((row[3]-row[2], row[4]-row[3], end-row[2]))
    result['working_ticks'] = len(control)
    for name, group in [('TB1', control), ('TL1', full)]:
        result[name] = dict(read_us=distribution([r for _, r, _ in group]),
                            cost_us=distribution([c for _, _, c in group]),
                            after_read_us=distribution([c-l-r for l, r, c in group]))
    return result


if __name__ == '__main__':
    print(json.dumps(compare_usb(Path(__file__).parent), indent=2))
