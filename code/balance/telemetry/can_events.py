"""TC1. Все принятые кадры TWAI до фильтрации, включая виртуальные оси Mini."""
from bisect import bisect_left
from collections import Counter
import json
from pathlib import Path
import struct
import sys
import zlib

from analyze import FRAME, END, analyze, distribution, require

EVENT = struct.Struct('<QIHBB8s')
FOOTER = struct.Struct('<4sIII')
CAPACITY = 131072


def split(data):
    require(len(data) >= FOOTER.size, 'Короткая запись TC1')
    tag, count, lost, crc = FOOTER.unpack_from(data, len(data)-FOOTER.size)
    require(tag == b'TCE1' and count <= CAPACITY and (not lost or count in (2048, CAPACITY)),
            'Некорректный итог TC1')
    require(zlib.crc32(data[:-4]) == crc, 'CRC TC1')
    n = len(data)-FOOTER.size-count*EVENT.size
    require(n >= END.size, 'Длина TC1')
    return data[:n], list(EVENT.iter_unpack(data[n:-FOOTER.size])), lost


def nearest_gap(times, start, end):
    i = bisect_left(times, start)
    return min(max(start-t, t-end, 0) for t in times[max(0, i-1):i+1])


def inspect_events(tl1, events, lost):
    info = analyze(tl1)
    ids, payloads, per_row, near = Counter(), Counter(), Counter(), Counter()
    virtual, errors, bad = [], [], []
    last = previous = cursor = 0
    seq = [0, 0]
    latest = [(0, bytes(8))]*2
    complete = events[-1][2] if lost else info['saved']
    for i in range(info['saved']):
        row = FRAME.unpack_from(tl1, i*FRAME.size)
        n63 = 0
        while cursor < len(events) and events[cursor][2] == i:
            rx, ident, _, dlc, flags, payload = events[cursor]
            require(last <= rx <= row[5] and rx > 0, 'Порядок RX')
            require(flags <= 3 and dlc <= 15 and ident <= (0x1fffffff if flags & 1 else 0x7ff),
                    'Поля кадра TC1')
            ids[f'{ident:#05x}/{dlc}/{flags}'] += 1
            if flags == 0 and dlc == 8:
                if ident in (33, 65):
                    j = (ident >> 5)-1
                    seq[j] += 1
                    latest[j] = rx, payload
                if ident == 63*32+1:
                    n63 += 1
                    virtual.append(rx)
                    payloads[payload.hex()] += 1
            last = rx
            cursor += 1
        if i < complete:
            for j in (0, 1):
                require(row[42+j] == seq[j] and row[10+j*2:12+j*2] == latest[j],
                        f'Расхождение TL1 и TC1 в строке {i}, узел {j+1}')
        if i >= complete:
            continue
        if n63:
            per_row[n63] += 1
        if row[63] > previous:
            errors.append(row[1])
            near[n63] += 1
        previous = row[63]
        if not row[73] & 1:
            bad.append((row[3], row[4]))
    require(cursor == len(events), 'Событие за пределами TL1')
    gaps = [b-a for a, b in zip(virtual, virtual[1:])]
    # Время извлечения из очереди, без привязки к фронтам на физической шине.
    distances = [nearest_gap(virtual, a, b) for a, b in bad] if virtual else []
    # Серия повторов с паузами менее 1 мс. Последняя может оборваться
    # на границе буфера, поэтому её длина является нижней оценкой.
    runs = []
    for t in virtual:
        if not runs or t-runs[-1][1] >= 1000:
            runs.append([t, t, 1])
        else:
            runs[-1][1] = t
            runs[-1][2] += 1
    return dict(events=len(events), dropped=lost, total=len(events)+lost,
                complete_rows=complete, ids=dict(ids), hb63=len(virtual),
                runs63=dict(Counter(r[2] for r in runs)),
                long_runs63=[dict(start_us=a, duration_us=b-a, count=n)
                             for a,b,n in runs if n>2][:100],
                invalid_imu_in_complete_rows=len(bad),
                payloads63=dict(payloads), per_row63=dict(per_row),
                interval63_us=distribution(gaps),
                short_interval63_us=distribution([g for g in gaps if g < 5000]),
                bus_errors=info['can_counts']['bus_errors'], bus_update_rows=len(errors),
                bus_update_rows_by_hb63=dict(near),
                bus_update_gap_ticks=dict(Counter(b-a for a, b in zip(errors, errors[1:]))),
                invalid_imu=info['invalid_imu'], invalid_to_hb63_us=distribution(distances),
                invalid_with_hb63_during_read=distances.count(0))


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    data = (folder/'run.bin').read_bytes() + (folder/'events.bin').read_bytes()
    print(json.dumps(inspect_events(*split(data)), indent=2))
