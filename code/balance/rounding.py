"""Офлайн-проверка накопления округлений в истории пути наблюдателя Force."""
import csv
import math
from pathlib import Path

import numpy as np
from balance import DT
from cycle_stats import CAP, ZERO, filtered, load
from force import Force

ROOT = Path(__file__).resolve().parent


class ExactPath:
    """Сумма приращений binary64 в единицах 2⁻¹⁰⁷⁴. Только для проверки на ПК."""
    scale = 1 << 1074

    def __init__(self, total=0):
        self.total = total

    def __add__(self, step):
        num, den = step.as_integer_ratio()
        # Новый объект сохраняет неизменными снимки истории в Force.path и samples.
        return ExactPath(self.total + num*(self.scale//den))

    def __sub__(self, other):
        return (self.total-other.total)/self.scale


def replay(name):
    rows = load((ROOT/name/'run.bin').read_bytes())
    ticks = rows[ZERO:]
    flags = rows[:, -1].astype(int) & 8191
    expected = np.where(np.arange(len(rows)) < ZERO, 0, 4096)
    if not np.array_equal(flags & ~16, expected):
        raise ValueError('Нужны непрерывные рабочие кадры')
    # В каждой паре меняется только источник угла. Между парами — только сумма пути.
    board, pc, precise_board, precise_pc = [Force('Tattu', step=.0001, age=2) for _ in range(4)]
    precise_board.distance = ExactPath()
    precise_pc.distance = ExactPath()
    traces = []
    for i, ((p, rate), (angle, velocity, torque)) in enumerate(zip(
            filtered(rows[:, :6].astype(np.int64)), ticks[:, 6:9].tolist()), ZERO):
        direct = board(0., angle, 0., rate, CAP)
        if (board.v_hat, direct) != (velocity, torque):
            raise ValueError(f'{name} — при угле ESP32 расхождение на такте {i}')
        u = pc(0., p, 0., rate, CAP)
        u1 = precise_board(0., angle, 0., rate, CAP)
        u2 = precise_pc(0., p, 0., rate, CAP)
        traces.append((pc.v_hat-velocity, u-torque,
                       precise_pc.v_hat-precise_board.v_hat, u2-u1,
                       precise_board.v_hat-velocity, u1-torque,
                       board.distance, pc.distance-board.distance,
                       abs(u) == CAP, abs(torque) == CAP, abs(u1) == CAP, abs(u2) == CAP))
    data = np.array(traces)
    if len(data) != len(ticks) or not np.isfinite(data).all():
        raise ValueError('Неполная или некорректная траектория')
    if not (data[:, 8:] == data[:, 8:9]).all():
        raise ValueError('Изменились такты насыщения')
    for pair, start in [('double', 0), ('exact_path', 2), ('path_change_board', 4)]:
        for unit, j in [('m_s', start), ('Nm', start+1)]:
            v = abs(data[:, j])
            yield (name, pair, unit, len(v), v.max(), ZERO+int(v.argmax()), np.count_nonzero(v > 1e-12))
    dv, distance, diff = data[:, 0], data[:, 6], data[:, 7]
    peak = int(abs(dv).argmax())
    last = peak-board.age
    first = last-board.window
    delta = diff[last]-diff[first]
    print(name, 'пик разности скорости на такте', peak+ZERO, 'путь', distance[last],
          'шаг double', math.ulp(distance[last]), 'разность приращений', delta,
          'вклад в скорость', -delta/(board.window*DT), 'факт', dv[peak],
          'насыщение', int(data[:, 8].sum()))


if __name__ == '__main__':
    # Потеря единицы в обычной сумме и восстановление разности точных снимков.
    a = ExactPath()+1e16
    assert (a+1.)-a == 1. and (a-ExactPath()) == 1e16
    table = [('record', 'pair', 'unit', 'ticks', 'max_abs', 'tick_at_max', 'above_1e-12')]
    for name in ('cycle', 'rest'):
        table.extend(replay(name))
    with (ROOT/'rounding.csv').open('w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(table)
