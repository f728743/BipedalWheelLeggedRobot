"""Проверка двух полных записей cycle и rest на одинаковых окнах."""
import csv
from pathlib import Path
import zlib

import numpy as np
from cycle_read import TEMP
from cycle_stats import CAP, ZERO, check, load

HZ = 200
OUT = Path('rest')


def temperature(data):
    if len(data) != TEMP.size:
        raise ValueError('Длина журнала температуры')
    *samples, crc = TEMP.unpack(data)
    if zlib.crc32(data[:-4]) != crc or -32768 in samples:
        raise ValueError('CRC или ошибка чтения температуры')
    return 25 + np.array(samples)/132.48


def spectrum(values):
    # Неперекрывающиеся окна по 4 секунды, мощность в каждой полосе 0,25 Гц.
    windows = values.reshape(-1, 4*HZ)
    weights = np.hanning(windows.shape[1])
    centered = windows - windows.mean(axis=1, keepdims=True)
    power = abs(np.fft.rfft(centered*weights, axis=1))**2
    power /= len(weights) * (weights@weights)
    power[:, 1:-1] *= 2
    return np.fft.rfftfreq(len(weights), 1/HZ), power.mean(axis=0)


def by_second(values):
    return values.reshape(-1, HZ)


def summarize(rows):
    initial = rows[:ZERO, :6].mean(axis=0)
    active = rows[ZERO:]
    gyro = (active[:, 3:6]-initial[3:6])*(250/32768)
    gx = gyro[:, 0]
    pitch = np.degrees(active[:, 6])
    torque = active[:, 8]
    readings = {'bias_x_dps': initial[3]*250/32768}
    for axis, vector in zip('xyz', gyro.T):
        readings[f'g{axis}_std_dps'] = vector.std()
    for axis, vector in zip('xyz', active[:, :3].T):
        readings[f'a{axis}_std_mg'] = vector.std()*1000/8192
    readings.update(gx_peak_dps=abs(gx).max(), gx_peak_tick=int(abs(gx).argmax())+ZERO,
                    gx_mean_dps=gx.mean(), angle_std_deg=pitch.std(),
                    angle_peak_deg=abs(pitch).max(), torque_rms_mNm=1000*np.sqrt(np.mean(torque**2)),
                    torque_peak_mNm=1000*abs(torque).max(),
                    saturation_ticks=np.count_nonzero(abs(torque) >= CAP))
    for label, series in [('gx_dps', gx), ('angle_deg', pitch)]:
        first, last = series[:60*HZ].mean(), series[-60*HZ:].mean()
        readings[label+'_first60'] = first
        readings[label+'_last60'] = last
        readings[label+'_delta60'] = last-first
    freq, power = spectrum(gx)
    band = (freq >= 9) & (freq <= 14)
    readings['gx_9_14_rms_dps'] = np.sqrt(power[band].sum())
    readings['gx_band_peak_hz'] = freq[band][power[band].argmax()]
    readings['gx_1s_max_std_dps'] = by_second(gx).std(axis=1).max()
    readings['gx_1s_median_std_dps'] = np.median(by_second(gx).std(axis=1))
    readings['gx_integral_deg'] = gx.sum()/HZ
    return readings, (freq, power), gx, pitch


def write(name, rows):
    with (OUT/name).open('w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(rows)


def blocks(values):
    return values.reshape(-1, 10).mean(axis=1)


def report():
    prev = load(Path('cycle/run.bin').read_bytes())
    current = load((OUT/'run.bin').read_bytes())
    temp = temperature((OUT/'run.temp').read_bytes())[ZERO//HZ:]
    timing, comparison = check(current)
    write('timing.csv', timing)
    write('comparison.csv', comparison)
    before, old_spectrum, old_rate, _ = summarize(prev)
    after, new_spectrum, rate, pitch = summarize(current)
    table = [('metric', 'cycle', 'rest')] + [(k, before[k], after[k]) for k in before]
    for row in table:
        print(*row)
    write('summary.csv', table)
    seconds = np.arange(len(temp))
    bias = by_second(rate).mean(axis=1)
    angle = by_second(pitch).mean(axis=1)
    write('seconds.csv', [('second', 'temp_C', 'gx_mean_dps', 'gx_std_dps', 'pitch_mean_deg'),
                          *zip(seconds, temp, bias, by_second(rate).std(axis=1), angle)])
    x, y = blocks(temp), blocks(bias)
    print('Температура, °C, мин/макс, средние первых/последних 60 с',
          temp.min(), temp.max(), temp[:60].mean(), temp[-60:].mean())
    print('Диапазон средних за 10 с', x.min(), x.max(), 'смещение X', y.min(), y.max())
    if x.std() > 0 and y.std() > 0:
        print('r(T, X), r(T, время), наклон (°/с)/°C',
              np.corrcoef(x, y)[0, 1], np.corrcoef(x, blocks(seconds))[0, 1], np.polyfit(x, y, 1)[0])
    plot(old_rate, rate, old_spectrum, new_spectrum, temp, bias)


def plot(old, rate, old_spectrum, new_spectrum, temp, bias):
    import matplotlib.pyplot as plt
    fig, grid = plt.subplots(2, 2, figsize=(12, 6.8), layout='constrained')
    fig.suptitle('ICM42688P    /    500 секунд при 200 Гц', fontsize=17, weight='bold')
    (a, b), (c, d) = grid
    times = np.arange(len(temp))+.5
    for series, (freq, power), name, color in [
            (old, old_spectrum, 'Предыдущая запись', '#b55722'),
            (rate, new_spectrum, 'Закреплённый корпус', '#036f75')]:
        a.semilogy(times, by_second(series).std(axis=1), color=color, label=name, lw=1.1)
        b.semilogy(freq[1:], np.sqrt(power[1:]), color=color, lw=1.25)
    a.legend(frameon=False, loc='upper right', fontsize=9)
    b.axvspan(9, 14, color='#e5c779', alpha=.23)
    b.set_xlim(0, 40)
    c.plot(times, temp, color='#c9dfe1', lw=.9)
    c.plot(blocks(times), blocks(temp), color='#036f75', lw=2)
    d.plot(times, bias, color='#c9dfe1', lw=.9)
    d.plot(blocks(times), blocks(bias), color='#036f75', lw=2)
    d.axhline(0, color='#486074', lw=.8, ls='--')
    for ax, title, unit in [(a, 'Разброс гироскопа X за секунду', 'СКО, °/с'),
                            (b, 'Спектр X в полосах по 0,25 Гц', 'RMS, °/с'),
                            (c, 'Температура кристалла', '°C'),
                            (d, 'Гироскоп X после вычитания нуля', 'Среднее, °/с')]:
        ax.set_title(title, loc='left', weight='bold', fontsize=12)
        ax.set_ylabel(unit)
        ax.set_xlabel('Частота, Гц' if ax is b else 'Время, с')
        if ax is not b:
            ax.set_xlim(0, len(temp))
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(alpha=.22)
    fig.savefig(OUT/'comparison.png', dpi=140)
    plt.close(fig)


if __name__ == '__main__':
    report()
