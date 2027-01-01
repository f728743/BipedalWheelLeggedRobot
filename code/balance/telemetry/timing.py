"""Проверка TB1 и сравнение времени контрольной серии с записью TL1."""
import argparse
import json
from pathlib import Path
import struct
import zlib

from analyze import analyze, distribution, END, FAULTS, FRAME, PERIOD, SLOTS, require, validate

TRACE = struct.Struct('<HHI')
TRACE_SIZE = SLOTS*TRACE.size+4+END.size


def baseline_report(data):
    require(len(data) == TRACE_SIZE, 'Неверная длина TB1')
    report = validate(data, baseline=True)
    trace = data[:SLOTS*TRACE.size]
    require(zlib.crc32(trace) == struct.unpack_from('<I', data, len(trace))[0], 'CRC трассы TB1')
    starts, reads, costs = [], [], []
    for tick, (late, read, cost) in enumerate(TRACE.iter_unpack(trace)):
        if not cost:
            require(not (late or read), f'Некорректный пропуск TB1 на такте {tick}')
            continue
        require(late < PERIOD and late+read <= cost, f'Метки TB1 на такте {tick}')
        starts.append(tick*PERIOD+late)
        reads.append(read)
        costs.append(cost)
    require(not report['dropped'] and len(starts) == report['saved']
            and max(costs, default=0) == report['peak_us']
            and sum(c >= PERIOD for c in costs) == report['late'], 'Сводка TB1 и метки расходятся')
    report['timing'] = dict(dt_us=distribution([b-a for a, b in zip(starts, starts[1:])]),
                            read_us=distribution(reads), cost_us=distribution(costs))
    report['reasons'] = [v for j, v in enumerate(FAULTS) if report['faults'] & (1 << j)]
    return report


def compare(baseline, logged):
    control, full = baseline_report(baseline), analyze(logged)
    require(control['synthetic'] == full['synthetic'], 'Разные источники данных')
    require(not control['faults'] and not full['faults'], 'Для сравнения нужны две серии без отказов')
    # В TL1 окончание записи доступно в следующем кадре. Исключаем такт 6399
    # из обеих выборок и первые 400 тактов установки нуля.
    off = list(TRACE.iter_unpack(baseline[:SLOTS*TRACE.size]))[400:-1]
    on = []
    for tick in range(400, SLOTS-1):
        offset = tick*FRAME.size
        _, _, due, start, read = struct.unpack_from('<4sI3Q', logged, offset)
        previous_end = FRAME.unpack_from(logged, offset+FRAME.size)[9]
        on.append((start-due, read-start, previous_end-due))
    result = dict(synthetic=full['synthetic'], count=len(off), first_tick=400, last_tick=SLOTS-2,
                  baseline_peak_us=control['peak_us'], logged_peak_us=full['peak_us'])
    for j, label in enumerate(('late_us', 'read_us', 'cost_us')):
        a, b = [distribution([r[j] for r in group]) for group in (off, on)]
        result[label] = dict(baseline=a, logged=b, delta={key: b[key]-a[key] for key in a})
    return result


def compare_sessions(control, logged):
    a, b = [json.loads((path/'session.json').read_text()) for path in (control, logged)]
    require(a['profile'] == 'TB1' and b['profile'] == 'TL1', 'Ожидались TB1 и TL1')
    for key in ('commit', 'serial', 'period_us', 'i2c_hz', 'can_bps', 'synthetic', 'knee_deg'):
        require(a[key] == b[key], f'Разные параметры серий {key}')
    result = compare((control/'run.bin').read_bytes(), (logged/'run.bin').read_bytes())
    require(a['synthetic'] == result['synthetic'], 'Не совпадает источник записи')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path, help='Каталог TB1')
    parser.add_argument('logged', type=Path, help='Каталог TL1')
    args = parser.parse_args()
    print(json.dumps(compare_sessions(args.baseline, args.logged), indent=2))
