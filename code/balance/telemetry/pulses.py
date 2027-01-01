"""TP1. Спады на RX трансивера, этап отказа Wire и контроль режима TWAI."""
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import zlib

from analyze import FRAME, END, SLOTS, distribution, require
from can_events import split, inspect_events

PULSE = struct.Struct('<3Q4H4BI')
TRAILER = struct.Struct('<4sIII')
MODES = ('off', 'listen')
STAGES = ('ok', 'write', 'endTransmission', 'requestFrom', 'readBytes')
LIMIT = 30000
MISSING = 65535


def unpack(data, mode):
    require(len(data) >= TRAILER.size, 'Короткая запись TP1')
    tag, count, listen, crc = TRAILER.unpack_from(data, len(data)-TRAILER.size)
    require(tag == b'TPE1' and count <= SLOTS and listen in (0, 1)
            and MODES[listen] == mode, 'Итог или режим TP1')
    require(zlib.crc32(data[:-4]) == crc, 'CRC TP1')
    cut = len(data)-TRAILER.size-count*PULSE.size
    require(cut > 0, 'Длина TP1')
    return data[:cut], data[cut:-TRAILER.size]


def delta(a, b, us):
    # Фильтр 500 нс, считаем только спады. С большим разрывом неоднозначен оборот.
    if MISSING in (a, b) or us > 10000:
        return None
    diff = (b-a) % LIMIT
    return diff if diff <= 2*(us+1) else None


def wire_fault(fields, flags):
    reg, stage, value, expected = fields
    status, burst = bool(flags & 64), bool(flags & 128)
    if not (status or burst):
        require(not any(fields), 'Лишняя ошибка Wire')
        return None
    reads = flags >> 13
    require(status != burst and 1 <= stage <= 4 and reg == (0x2d if status else 0x1f)
            and (reads == 0 if status else 1 <= reads <= 7), 'Этап Wire')
    n = 1 if status else 12
    require(expected == (1 if stage == 1 else 0 if stage == 2 else n)
            and (value > 0 if stage == 2 else value < expected), 'Результат Wire')
    return dict(register=hex(reg), attempt=reads, stage=STAGES[stage], result=value, expected=expected)


def inspect_pulses(tl1, trace, mode):
    require(mode in MODES and len(tl1)-END.size == len(trace)//PULSE.size*FRAME.size
            and len(trace) % PULSE.size == 0, 'Число срезов TP1')
    rows = FRAME.iter_unpack(tl1[:-END.size])
    groups = {name: dict(active=0, failed_active=0, quiet=0, failed_quiet=0, excluded=0,
                         failed_excluded=0) for name in ('fixed', 'actual', 'period')}
    failures, periods, ends = [], [], []
    stages = Counter()

    def record(key, edges, failed):
        group = 'excluded' if edges is None else 'active' if edges else 'quiet'
        groups[key][group] += 1
        groups[key]['failed_'+group] += failed

    previous = None
    wraps = missing = excluded_periods = 0
    run = longest = 0
    for r, p in zip(rows, PULSE.iter_unpack(trace)):
        tick, due, start, read, snap, finish = r[1:7]
        t0, t1, t2, a, b, c, reserved = p[:7]
        require(p[-1] == tick and not reserved and start <= t0 <= read <= t1 <= snap
                and t2 >= max(finish, due+2000) and (not previous or previous[2] <= start),
                f'Метки TP1, такт {tick}')
        require(all(v < LIMIT or v == MISSING for v in (a,b,c)), 'Диапазон PCNT')
        missing += (a,b,c).count(MISSING)
        if mode == 'off':
            # Нулевые пакеты и счётчики проверены анализатором TL1.
            require(r[65] == 1 and not any(r[38:65]),
                    'Данные TWAI при выключенном драйвере')
        if previous:
            prev_time, prev_count, _, prev_tick, prev_failed = previous
            d = delta(prev_count, a, t0-prev_time)
            if d is None or tick != prev_tick+1:
                d = None
                excluded_periods += 1
                run = 0
            else:
                wraps += a < prev_count
                periods.append(d)
                run = run+1 if d else 0
                longest = max(longest, run)
            record('period', d, prev_failed)
        ends.append(t2-due)
        actual = delta(a, b, t1-t0)
        fixed = delta(a, c, t2-t0) if t0-due <= 50 and t2-due <= 2050 else None
        failed = int(not r[73] & 1)
        previous = t0, a, t2, tick, failed
        record('fixed', fixed, failed)
        record('actual', actual, failed)
        fault = wire_fault(p[7:11], r[72])
        if fault:
            stages[fault['stage']] += 1
        if failed:
            failures.append(dict(tick=tick, flags=r[72] & 8191, read_us=read-start,
                                 fixed_edges=fixed, actual_edges=actual, wire=fault))
    return dict(twai=mode, **groups, missing_samples=missing, wraps=wraps,
                periods=len(periods), excluded_periods=excluded_periods, edges=sum(periods),
                active_periods=sum(d > 0 for d in periods), longest_active_run=longest,
                edges_per_period=distribution(periods), window_end_us=distribution(ends),
                wire_stages=dict(stages), invalid_imu=len(failures), failures=failures)


def inspect(data, mode):
    tc, trace = unpack(data, mode)
    tl1, events, lost = split(tc)
    require(mode != 'off' or not (events or lost), 'События TWAI при выключенном драйвере')
    event_info = inspect_events(tl1, events, lost)
    info = inspect_pulses(tl1, trace, mode)
    return tl1, event_info, info, len(tc)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    mode = json.loads((folder/'session.json').read_text())['twai']
    data = b''.join((folder/name).read_bytes() for name in ('run.bin', 'events.bin', 'pulses.bin'))
    print(json.dumps(inspect(data, mode)[2], indent=2))
