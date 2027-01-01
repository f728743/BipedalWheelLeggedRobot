"""Два колеса. Разбор готовой записи TL1 без обращения к USB."""
from bisect import bisect_left
import collections
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze import FRAME, PERIOD, analyze, distribution


def inspect_log(data):
    info = analyze(data)
    result = {k: info[k] for k in ('synthetic', 'saved', 'peak_us', 'faults', 'pitch_checked',
                                   'invalid_imu', 'can_counts')}
    rows = [FRAME.unpack_from(data, i*FRAME.size) for i in range(info['saved'])]
    result['nodes'] = {}
    for node in (1, 2):
        states, errors = collections.Counter(), collections.Counter()
        last = 0
        for row in rows:
            seq = row[41+node]
            if seq == last:
                continue
            # В Mini 0.5.1 второе слово heartbeat целиком занято состоянием.
            error, state = struct.unpack('<II', row[9+2*node])
            states[state] += 1
            errors[hex(error)] += 1
            last = seq
        hb = info['sources'][f'hb{node}']
        result['nodes'][node] = dict(received=hb['received'], observed=sum(states.values()),
            states=dict(states), errors=dict(errors), interval_us=hb['interval_us'],
            max_age_us=hb['age_us']['max'] if hb['age_us'] else None,
            stale=hb['stale'], absent=hb['absent'],
            enc=info['sources'][f'enc{node}']['received'],
            iq=info['sources'][f'iq{node}']['received'],
            bus=info['sources'][f'bus{node}']['received'])

    # Счётчик TWAI накопительный. Время события ограничено соседними срезами.
    changes, invalid = [], []
    counts = collections.Counter()
    previous = 0
    for row in rows:
        tick, flags = row[1], row[72]
        if row[63] > previous:
            changes.append((tick, row[63]-previous))
        previous = row[63]
        if not row[73] & 1:
            invalid.append(tick)
            for bit, name in [(8, 'no_data'), (64, 'status_error'),
                              (128, 'sample_error'), (256, 'no_pair')]:
                if flags & bit:
                    counts[name] += 1
    result.update(imu_reasons=dict(counts), first_invalid_tick=next(iter(invalid), None),
                  bus_error_updates=len(changes), first_updates=changes[:3],
                  coincident_ticks=len(set(invalid).intersection(t for t, _ in changes)))
    # Отмечаем, в каких срезах появился хотя бы один новый heartbeat.
    # Момент извлечения из очереди не совпадает с началом кадра на шине.
    last = (0, 0)
    fresh = set()
    for row in rows:
        if row[42:44] != last:
            fresh.add(row[1])
            last = row[42:44]
    result.update(wheel_hb_ticks=len(fresh), invalid_on_wheel_hb=len(fresh.intersection(invalid)))
    # Ближайшая из наблюдавшихся меток RX относительно окна чтения.
    # Следующий heartbeat может попасть лишь в следующий срез TL1.
    rx_times = sorted({row[i] for row in rows for i in (10, 12) if row[i]})
    windows = []
    for row in rows:
        if row[73] & 1:
            continue
        start, end = row[3:5]
        i = bisect_left(rx_times, start)
        nearby = rx_times[max(i-1, 0):i+1]
        delta = min((max(start-t, t-end, 0) for t in nearby), default=None)
        windows.append(dict(tick=row[1], read_us=end-start, nearest_rx_gap_us=delta))
    result['invalid_windows'] = windows
    # Каждой метке ID 1 сопоставляем ближайшую ID 2 в пределах половины
    # номинального периода heartbeat. Неполные пары на краях не учитываем.
    left, right = (sorted({r[k] for r in rows if r[k]}) for k in (10, 12))
    gaps = []
    for t in left:
        i = bisect_left(right, t)
        gap = min((abs(t-u) for u in right[max(i-1, 0):i+1]), default=None)
        if gap is not None and gap < 50000:
            gaps.append(gap)
    result.update(pairs=len(gaps), wheel_rx_gap_us=distribution(gaps))
    result['bus_update_gap_ticks'] = dict(collections.Counter(
        b[0]-a[0] for a, b in zip(changes, changes[1:])))
    # Проверяем постоянный период в конце записи, не предполагая фиксированную фазу.
    if len(changes) >= 4:
        gap = changes[-1][0]-changes[-2][0]
        i = len(changes)-1
        while i and changes[i][0]-changes[i-1][0] == gap:
            i -= 1
        if len(changes)-i >= 4:
            anchor = changes[i][0]
            phases = [(t-anchor) % gap for t in invalid if t >= anchor]
            result['periodic_tail'] = dict(first_tick=anchor, last_tick=changes[-1][0],
                updates=len(changes)-i, period_us=gap*PERIOD, imu_events=len(phases),
                imu_phase_tick=distribution(phases))
    return result


if __name__ == '__main__':
    print(json.dumps(inspect_log(Path(sys.argv[1]).read_bytes()), indent=2))
