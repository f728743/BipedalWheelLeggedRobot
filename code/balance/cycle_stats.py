"""Потактовая проверка принятой серии и независимое воспроизведение в Python."""
from collections import Counter
import argparse
import csv
import math
from pathlib import Path
import zlib

import numpy as np
from cycle_read import COUNT, FRAME, TAG
from force import Force

ZERO = 400
PERIOD = 5000
CAP = .096


def load(data):
    if len(data) != COUNT * FRAME.size:
        raise ValueError('Неполная серия или лишние данные')
    rows = []
    for i, row in enumerate(FRAME.iter_unpack(data)):
        chunk = data[i*FRAME.size:(i+1)*FRAME.size]
        if row[0] != TAG + i or zlib.crc32(chunk[:-4]) != row[-1]:
            raise ValueError(f'Номер или CRC кадра {i}')
        rows.append(row[1:-1])
    return np.array(rows)


def filtered(samples):
    # Повторяем порядок сложений double при установке нуля.
    y, z, bias = (sum(int(v)/ZERO for v in column)
                  for column in samples[:ZERO, 1:4].T)
    if not 6144 < y < 10240:
        raise ValueError('Не подтверждена исходная ориентация')
    pitch = previous = None
    for ax, ay, az, gx, _, _ in samples[ZERO:].tolist():
        raw = math.atan2(z*ay-y*az, y*ay+z*az)
        rate = (gx-bias)*(250/32768)*(math.pi/180)
        if previous is None:
            pitch = raw
        else:
            pitch += .0025*(previous+rate)
            if (.9*8192)**2 <= ax*ax+ay*ay+az*az <= (1.1*8192)**2:
                delta = raw-pitch
                pitch += (.005/.255)*math.atan2(math.sin(delta), math.cos(delta))
        previous = rate
        yield pitch, rate


def reference(samples, board_pitch):
    ctrl = Force('Tattu', step=.0001, age=2)
    same = Force('Tattu', step=.0001, age=2)
    for (pitch, rate), board in zip(filtered(samples), board_pitch.tolist()):
        torque = ctrl(0., pitch, 0., rate, CAP)
        # Вторая траектория отделяет расхождение фильтра от вычислений Force.
        direct = same(0., board, 0., rate, CAP)
        yield pitch, ctrl.v_hat, torque, same.v_hat, direct


def check(rows):
    samples = rows[:, :6].astype(np.int64)
    outputs = rows[:, 6:9]
    late, read, total, status = rows[:, 9:].astype(np.int64).T
    reads, flags = status >> 13, status & 8191
    print('Чтения / флаги', Counter(reads.tolist()), Counter(flags.tolist()))
    print('Чтений пакета', reads.sum(), 'рабочих', reads[ZERO:].sum())
    failed = np.flatnonzero(flags & ~(4096 | 16))
    if len(failed):
        i = failed[0]
        raise ValueError(f'Проверить отказ или отбраковку на такте {i}, флаги {flags[i]}')
    if not np.array_equal((flags & 4096) != 0, np.arange(len(rows)) >= ZERO):
        raise ValueError('Нарушена последовательность запуска')
    if np.any(reads < 2) or np.any((reads > 2) != ((flags & 16) != 0)):
        raise ValueError('Число чтений не соответствует флагам')
    if np.any(read > total) or np.any(late + total >= PERIOD):
        raise ValueError('Нарушение временного бюджета')
    norm2 = (samples[:, :3]**2).sum(axis=1)
    if (np.any(samples == -32768) or np.any((norm2 < 4096**2) | (norm2 > 12288**2))
            or np.any(abs(np.diff(samples, axis=0)) > [2048]*3 + [5243]*3)):
        raise ValueError('Принята недопустимая выборка IMU')
    if not np.isfinite(outputs).all() or outputs[:ZERO].any() or np.any(abs(outputs[:, 2]) > CAP):
        raise ValueError('Недопустимый выход')
    actual = outputs[ZERO:]
    expected = np.array(list(reference(samples, actual[:, 0])))
    if not np.isfinite(expected).all():
        raise ValueError('Некорректный результат эталона')
    independent = abs(actual - expected[:, :3])
    direct = abs(actual[:, 1:] - expected[:, 3:])
    comparisons = [('input', 'output', 'max_abs_error', 'tick_at_max', 'nonzero', 'above_1e-12')]
    for source, diff, labels in [('imu', independent, ('rad', 'm_s', 'Nm')),
                                 ('board_pitch', direct, ('m_s', 'Nm'))]:
        for label, v in zip(labels, diff.T):
            peak = int(v.argmax()) + ZERO if v.any() else ''
            comparisons.append((source, label, v.max(), peak, np.count_nonzero(v),
                                np.count_nonzero(v > 1e-12)))
    if np.any(independent > 1e-12):
        print('ВНИМАНИЕ. Полный пересчёт превысил 1e-12', *independent.max(axis=0))
    if direct.any() or np.any(independent[:, 0] > 1e-12):
        raise ValueError('Расхождение с Python')
    saturated = abs(actual[:, 2]) >= CAP
    if np.any(saturated != (abs(expected[:, 2]) >= CAP)):
        raise ValueError('Различается набор тактов с насыщением')
    intervals = PERIOD + np.diff(late)
    print('Интервал, мкс', intervals.min(), intervals.max())
    print('Мин. запас по всей серии, мкс', PERIOD - (late+total).max())
    print('СКО угла, °', np.degrees(actual[:, 0]).std())
    print('Пиковые модули', *abs(actual).max(axis=0))
    print('Насыщение', np.count_nonzero(saturated))
    print('Повтор всех шести кодов между тактами',
          np.count_nonzero((np.diff(samples, axis=0) == 0).all(axis=1)))
    summary = [('stage', 'ticks', 'min_us', 'mean_us', 'p99_us', 'max_us')]
    for stage, values in [('late', late), ('read', read), ('compute', total-read),
                          ('total', total), ('from_due', late+total)]:
        v = values[ZERO:]
        summary.append((stage, len(v), v.min(), v.mean(),
                        np.percentile(v, 99, method='inverted_cdf'), v.max()))
    return summary, comparisons


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--strict', action='store_true',
                        help='Завершить с ошибкой при любом превышении 1e-12')
    args = parser.parse_args()
    summary, comparisons = check(load(Path('cycle/run.bin').read_bytes()))
    for name, table in [('timing', summary), ('comparison', comparisons)]:
        with Path(f'cycle/{name}.csv').open('w', newline='') as f:
            csv.writer(f, lineterminator='\n').writerows(table)
        for row in table:
            print(*row)
    if args.strict and any(row[-1] for row in comparisons[1:]):
        raise SystemExit('Строгий порог 1e-12 не выдержан')
