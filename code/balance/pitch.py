"""Офлайн-анализ относительного наклона вокруг осей ICM42688P."""
import csv
from pathlib import Path

import numpy as np
from cycle_read import FRAME, decode

ROOT = Path(__file__).with_name('pitch')
HZ, ZERO = 200, 400


def recording(name):
    """Проверить и прочитать непрерывное начало сеанса без восстановления пропусков."""
    data = (ROOT / f'{name}.frames').read_bytes()
    frames = {}
    decode(bytearray(data), frames)
    if (len(frames) < ZERO or list(frames) != list(range(len(frames)))
            or len(data) != len(frames)*FRAME.size):
        raise ValueError(f'{name} — порядок, длина или CRC')
    return np.array(list(FRAME.iter_unpack(data)))[:, 1:-1]


def angles(zero, samples):
    """Три проекции в градусах. Вращение вокруг вертикали по g не наблюдается."""
    gravity = np.asarray(samples, dtype=float)[..., :3]
    ref = np.asarray(zero, dtype=float)[:3]
    cross = np.cross(gravity, ref)
    dot = np.sum(gravity*ref, axis=-1, keepdims=True) - gravity*ref
    projected = np.linalg.norm(np.cross(ref, np.eye(3)), axis=1)
    return np.where(projected > .5*np.linalg.norm(ref),
                    np.degrees(np.arctan2(cross, dot)), np.nan)


def describe(samples, ref):
    a = samples[:, :3]
    g = (samples[:, 3:6]-ref[3:6])*250/32768
    avg = a.mean(axis=0)
    return (angles(ref, avg), angles(ref, a).std(axis=0),
            g.std(axis=0), np.linalg.norm(avg)/8192)


def integrated(samples):
    bias = samples[:ZERO, 3:6].mean(axis=0)
    rates = (samples[:, 3:6]-bias)*250/32768
    return rates.cumsum(axis=0)/HZ


def summarize(rows, windows):
    ref = rows[:ZERO, :6].mean(axis=0)
    integral = integrated(rows)
    flags = rows[:, -1].astype(int) & 8191
    end = ZERO
    for start, stop, target in windows:
        if not end <= start < stop <= len(rows):
            raise ValueError('Пересечение окон или выход за пределы записи')
        end = stop
        part = rows[start:stop]
        a, sd, rate_sd, norm = describe(part, ref)
        state = flags[start:stop]
        active = (state & 4096) != 0
        if active.any() != active.all():
            raise ValueError('Смена состояния в окне')
        mode = 'active' if active.all() else ('rejected' if (state & 256).any() else 'locked')
        x, y, z = integral[start:stop].mean(axis=0)
        board = np.degrees(part[:, 6])
        yield [start, stop, target, mode, a[0], a[2], sd[0], norm, rate_sd[0], x, y, z,
               a[0]-target, board.mean() if active.all() else '',
               board.std() if active.all() else '', board.mean()-target if active.all() else '']


def report():
    windows = {}
    with (ROOT / 'windows.csv').open() as f:
        for row in csv.DictReader(f):
            windows.setdefault(row['record'], []).append(
                (int(row['start']), int(row['stop']), float(row['reference_deg'])))
    with (ROOT / 'summary.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['record', 'start', 'stop', 'reference_deg', 'mode', 'acc_x_deg', 'acc_z_deg',
                         'acc_x_std_deg', 'norm_g', 'gx_std_dps', 'integral_x_deg',
                         'integral_y_deg', 'integral_z_deg', 'acc_diff_deg', 'board_deg',
                         'board_std_deg', 'board_diff_deg'])
        for name, intervals in windows.items():
            rows = recording(name)
            for summary in summarize(rows, intervals):
                writer.writerow([name]+summary)
    from cycle_stats import check
    repeat = recording('repeat')
    locked = np.flatnonzero(repeat[:, -1].astype(int) & 32)
    active = repeat[:locked[0]]
    timing, comparison = check(active)
    for name, table in [('timing', timing), ('comparison', comparison)]:
        with (ROOT / f'{name}.csv').open('w', newline='') as f:
            csv.writer(f, lineterminator='\n').writerows(table)
    plot(active, windows['repeat'], len(repeat))


def plot(rows, windows, count):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from cycle_stats import CAP

    fig, axes = plt.subplots(3, 1, figsize=(11, 6.5), sharex=True, height_ratios=[2, 1, 1],
                            layout='constrained')
    t = np.arange(len(rows))/HZ
    pitch, speed, torque = rows[:, 6:9].T
    for ax in axes:
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(color='#e2e8ef')
        ax.set_axisbelow(True)
        ax.set_xlim(0, count/HZ)
        ax.axvspan(len(rows)/HZ, count/HZ, color='#f7e7e5')
    axes[0].plot(t[ZERO:], np.degrees(pitch[ZERO:]), color='#006a83', lw=1.5, label='Фильтр ESP32-S3')
    for idx, (start, stop, target) in enumerate(windows):
        axes[0].plot([start/HZ, stop/HZ], [target]*2, color='#db651f', lw=3,
                     label='Уровень смартфона' if idx == 0 else None)
    axes[0].legend(loc='upper left', frameon=False)
    axes[0].text((len(rows)+count)/(2*HZ), -6, 'Блокировка', rotation=90, ha='center',
                 va='center', color='#852e27')
    axes[0].set_ylabel('Тангаж, °')
    axes[1].plot(t[ZERO:], speed[ZERO:]*1000, lw=.9, color='#44629a')
    axes[1].set_ylabel('Оценка скорости,\nмм/с')
    axes[2].plot(t[ZERO:], torque[ZERO:]*1000, lw=.7, color='#53657d')
    sat = abs(torque) >= CAP
    axes[2].scatter(t[sat], torque[sat]*1000, color='#c03431', s=2, label='Насыщение')
    axes[2].legend(loc='upper left', frameon=False)
    axes[2].set_ylabel('Расчётный момент,\nмН·м')
    axes[2].set_xlabel('Время от начала повторной записи, с')
    fig.suptitle('Ручные наклоны корпуса  ·  200 Гц  ·  энкодеры модельные, приводы отключены')
    fig.savefig(ROOT / 'repeat.png', dpi=140)
    plt.close(fig)


if __name__ == '__main__':
    report()
