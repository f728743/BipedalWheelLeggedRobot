"""TL1. Проверка целостности, повтор фильтра и экспорт синхронных срезов."""
import argparse
import csv
import json
import math
import struct
import zlib
from collections import defaultdict
from pathlib import Path

SLOTS, PERIOD = 6400, 5000
FRAME = struct.Struct('<4sI6QdQ' + 'Q8s'*14 + '4Q14I4I6I6h7I')
END = struct.Struct('<4s7IQII')
SOURCES = [f'{name}{i+1}' for name, count in
           [('hb', 4), ('enc', 2), ('iq', 4), ('bus', 4)] for i in range(count)]
FAULTS = 'imu zero deadline skipped can_down can_loss malformed axis heartbeat encoder overflow'.split()
GYRO = (250/32768)*(math.pi/180)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(chunk, layout, tag):
    require(len(chunk) == layout.size and chunk[:4] == tag, f'Размер или сигнатура {tag}')
    fields = layout.unpack(chunk)
    require(zlib.crc32(chunk[:-4]) == fields[-1], f'CRC {tag}')
    return fields[1:-1]


def validate(data, baseline=False):
    saved, skipped, dropped, late, peak, first, source, when, faults = verify(
        data[-END.size:], END, b'TBE1' if baseline else b'TLE1')
    require(saved+skipped+dropped == SLOTS and (baseline or len(data) == saved*FRAME.size+END.size),
            'Неполная серия или неверные счётчики')
    require(source in (0, 8) and first & ~faults == 0 and bool(first) == bool(when)
            and bool(first) == bool(faults) and bool(skipped) == bool(faults & 8)
            and bool(dropped) == bool(faults & 1024) and bool(late) == bool(faults & 4)
            and bool(late) == (peak >= PERIOD), 'Противоречие в итоге серии')
    return dict(saved=saved, skipped=skipped, dropped=dropped, late=late, peak_us=peak,
                first=first, first_us=when or None, faults=faults, synthetic=bool(source))


def distribution(values):
    if not values:
        return None
    v = sorted(values)
    return dict(min=v[0], median=v[(len(v)-1)//2], p99=v[math.ceil(.99*len(v))-1], max=v[-1])


class Filter:
    def __init__(self):
        self.y = self.z = self.bias = 0.
        self.pitch = self.prev = None

    def update(self, tick, raw):
        ax, ay, az, gx, _, _ = raw
        if tick < 400:
            self.y += ay/400
            self.z += az/400
            self.bias += gx/400
            return None
        angle = math.atan2(self.z*ay-self.y*az, self.y*ay+self.z*az)
        rate = (gx-self.bias)*GYRO
        if self.prev is None:
            self.pitch = angle
        else:
            self.pitch += .0025*(self.prev+rate)
            if (.9*8192)**2 <= ax*ax+ay*ay+az*az <= (1.1*8192)**2:
                d = angle-self.pitch
                self.pitch += (.005/.255)*math.atan2(math.sin(d), math.cos(d))
        self.prev = rate
        return self.pitch


class Source:
    def __init__(self):
        self.seq = self.rx = self.repeated = self.stale = self.unseen = 0
        self.payload = None
        self.ages, self.intervals = [], []

    def update(self, row, name, seq, rx, payload, limit, calibration):
        now = row['snapshot_us']
        require(self.seq <= seq and self.rx <= rx <= now, f'Порядок {name}')
        age = now-rx if seq else None
        if not seq:
            require(not rx and not any(payload), f'Пустой пакет {name}')
        elif seq == self.seq:
            require((rx, payload) == (self.rx, self.payload), f'Подмена повтора {name}')
            self.repeated += 1
        else:
            if self.seq and seq == self.seq+1:
                self.intervals.append(rx-self.rx)
            self.unseen += seq-self.seq-1
        self.seq, self.rx, self.payload = seq, rx, payload
        if age is not None:
            self.ages.append(age)
        stale = age is not None and limit is not None and age > limit
        self.stale += stale
        row[name+'_seq'] = seq
        row[name+'_rx_us'] = rx if seq else None
        row[name+'_age_us'] = age
        if name.startswith('hb'):
            error, state = struct.unpack_from('<IB', payload)
            row[name+'_axis_error'] = error if seq else None
            row[name+'_state'] = state if seq else None
        else:
            a, b = struct.unpack('<ff', payload)
            require(math.isfinite(a) and math.isfinite(b), f'Неконечное число {name}')
            labels = {'enc': ('turns', 'turn_s'), 'iq': ('set_A', 'measured_A'),
                      'bus': ('V', 'A')}[name[:-1]]
            for label, value in zip(labels, (a, b)):
                row[name+'_'+label] = value if seq else None
            # Mini 0.5.1 заполняет второе слово 0x17 нулями. Ток шины
            # определён лишь в синтетическом профиле с известной раскладкой.
            if name.startswith('bus') and not row['synthetic']:
                row[name+'_A'] = None
            if name.startswith('enc'):
                row[name+'_rx_minus_read_us'] = rx-row['read_end_us'] if seq else None
                row[name+'_m'] = row[name+'_m_s'] = None
                if calibration and seq:
                    scale, zero = calibration[name]
                    row[name+'_m'] = (a-zero)*scale
                    row[name+'_m_s'] = b*scale
        return stale

    def report(self, count):
        return dict(received=self.seq, absent=count-len(self.ages), repeated=self.repeated,
                    stale=self.stale, between_snapshots=self.unseen,
                    age_us=distribution(self.ages), interval_us=distribution(self.intervals))


def analyze(data, output=None, calibration=None):
    info = validate(data)
    sources = {name: Source() for name in SOURCES}
    times = defaultdict(list)
    filt = Filter()
    origin = prev_start = None
    previous_due = previous_finish = 0
    prev_tick, gaps, checked, usable, invalid, peak_error = -1, 0, 0, 0, 0, 0.
    locked = False
    latch = (0, 0)
    previous_raw = None
    repeats = 0
    bus_counts = (0, 0, 0, 0)
    errors = {}
    seen_faults = 0
    for i in range(info['saved']):
        f = verify(data[i*FRAME.size:(i+1)*FRAME.size], FRAME, b'TLR1')
        tick, due, start, read, snap, finish, when, pitch, previous_end = f[:9]
        packets, error_times, seq, masks = f[9:37], f[37:41], f[41:55], f[55:59]
        bad, missed, overrun, bus, queued, down = f[59:65]
        counts = (bad, missed, overrun, bus)
        require(all(a <= b for a, b in zip(bus_counts, counts)), f'Счётчики CAN, такт {tick}')
        bus_counts = counts
        raw = f[65:71]
        flags, status, missing, stale, fault, first = f[71:]
        if origin is None:
            origin = due-tick*PERIOD
        gap = tick-prev_tick-1
        require(gap >= 0 and tick < SLOTS and due == origin+tick*PERIOD
                and due <= start < due+PERIOD and start <= read <= snap <= finish
                and finish-due <= info['peak_us'], f'Расписание, такт {tick}')
        require((not i and not previous_end) or (i and previous_finish <= previous_end <= start
                and previous_end-previous_due <= info['peak_us']), f'Запись кадра перед {tick}')
        previous_cost = previous_end-previous_due
        previous_write = previous_end-previous_finish
        previous_due, previous_finish = due, finish
        gaps += gap
        row = dict(tick=tick, gap=gap, due_us=due, start_us=start, read_end_us=read,
                   snapshot_us=snap, finish_us=finish, dt_us=start-prev_start if i else None,
                   late_us=start-due, read_us=read-start, previous_write_us=previous_write if i else None,
                   previous_cost_us=previous_cost if i else None, read_age_us=snap-read,
                   compute_us=finish-snap, total_us=finish-due, queued=queued,
                   malformed=bad, missed=missed, overrun=overrun, bus_errors=bus, down=down,
                   reads=flags >> 13, imu_flags=flags & 8191, missing=missing, stale=stale,
                   fault=fault, first=first, first_us=when or None, inputs_ok=int(bool(status & 4)),
                   motion_enabled=0, synthetic=int(info['synthetic']))
        prev_tick, prev_start = tick, start
        for key in ('dt_us', 'late_us', 'read_us', 'read_age_us', 'compute_us', 'total_us', 'previous_write_us',
                    'previous_cost_us', 'queued'):
            if row[key] is not None:
                times[key].append(row[key])
        absent = old = 0
        for j, (name, source) in enumerate(sources.items()):
            limit = 300000 if j < 4 else 10000 if j < 6 else None
            rx, payload = packets[2*j:2*j+2]
            if source.update(row, name, seq[j], rx, payload, limit, calibration):
                old |= 1 << j
            if j in (4, 5) and seq[j] and status & 1:
                times[name+'_rx_minus_read_us'].append(rx-read)
            if j < 6 and not seq[j]:
                absent |= 1 << j
            if j < 4:
                row[name+'_first_error'] = masks[j] or None
                row[name+'_first_us'] = error_times[j] or None
                if masks[j]:
                    errors.setdefault(name, [masks[j], error_times[j]])
                require(errors.get(name, [0, 0]) == [masks[j], error_times[j]]
                        and error_times[j] <= snap and (not row[name+'_axis_error'] or masks[j]),
                        f'История ошибки {name}, такт {tick}')
        require((absent, old) == (missing, stale), f'Возраст CAN, такт {tick}')
        lost = old | (absent if tick >= 60 else 0)
        sample = not (flags & (8 | 64 | 128 | 256))
        invalid += not sample
        require(bool(status & 1) == sample and bool(status & 8) == info['synthetic']
                and status < 16 and (not sample or 2 <= flags >> 13 <= 7), f'Статус IMU, такт {tick}')
        if sample:
            require(-32768 not in raw and 4096**2 <= sum(v*v for v in raw[:3]) <= 12288**2,
                    f'Коды IMU, такт {tick}')
            if previous_raw is not None:
                repeats += raw == previous_raw
                require(all(abs(a-b) <= limit for a, b, limit in
                            zip(raw, previous_raw, [2048]*3+[5243]*3)), f'Скачок IMU, такт {tick}')
            previous_raw = raw
        for j, key in enumerate(('ax', 'ay', 'az', 'gx', 'gy', 'gz')):
            row[key+'_raw'] = raw[j]
            row[key+('_m_s2' if j < 3 else '_rad_s')] = (
                raw[j]*(9.80665/8192 if j < 3 else GYRO) if sample else None)
        # Срок мог истечь между копией предыдущего кадра и следующим тактом.
        if previous_cost >= PERIOD:
            seen_faults |= 4
            if not latch[0]:
                latch = (4, previous_end)
            locked = True
        locked |= bool(gap or not sample or snap-due >= PERIOD)
        expected = None if locked else filt.update(tick, raw)
        zero_bad = not locked and tick == 399 and not 6144 < filt.y < 10240
        locked |= zero_bad or finish-due >= PERIOD
        if locked:
            expected = None
        conditions = [not sample, zero_bad, finish-due >= PERIOD, gap, down, missed or overrun or bus,
                      bad, any(masks), lost & 15, lost & 48]
        expected_fault = sum(1 << bit for bit, value in enumerate(conditions) if value)
        require(fault == expected_fault, f'Причина отказа, такт {tick}')
        seen_faults |= fault
        if fault and not latch[0]:
            latch = (fault, finish)
        require((first, when) == latch and (not first or latch == (info['first'], info['first_us'])),
                f'Блокировка, такт {tick}')
        require(bool(status & 2) == (expected is not None)
                and bool(status & 4) == (expected is not None and not first and not absent and not old),
                f'Достоверность, такт {tick}')
        row['pitch_rad'] = pitch if expected is not None else None
        error = abs(pitch-(expected or 0.))
        require(error <= 1e-12, f'Тангаж, такт {tick}, ошибка {error}')
        peak_error = max(peak_error, error)
        checked += expected is not None
        usable += row['inputs_ok']
        if output is not None:
            if not i:
                writer = csv.DictWriter(output, fieldnames=row.keys())
                writer.writeheader()
            writer.writerow(row)
    require(gaps <= info['skipped'] and not (seen_faults & ~info['faults']), 'Сводка и кадры расходятся')
    info.update(gaps_in_rows=gaps, pitch_checked=checked, pitch_max_error_rad=peak_error,
                inputs_ok=usable, invalid_imu=invalid, repeated_raw_imu=repeats, first_axis_errors=errors,
                can_counts=dict(zip(('malformed', 'missed', 'overrun', 'bus_errors'), bus_counts)),
                reasons=[v for j, v in enumerate(FAULTS) if info['faults'] & (1 << j)],
                timing={k: distribution(v) for k, v in times.items()},
                sources={k: s.report(info['saved']) for k, s in sources.items()})
    return info


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--csv', type=Path)
    parser.add_argument('--wheels', nargs=4, type=float, metavar=('M1', 'ZERO1', 'M2', 'ZERO2'),
                        help='Знаковые метры за оборот энкодера и нули в оборотах')
    args = parser.parse_args()
    calibration = None
    if args.wheels:
        if not all(map(math.isfinite, args.wheels)) or not all(args.wheels[::2]):
            parser.error('Недопустимая калибровка')
        calibration = dict(enc1=args.wheels[:2], enc2=args.wheels[2:])
    data = args.log.read_bytes()
    if args.csv:
        with args.csv.open('x', newline='') as output:
            result = analyze(data, output, calibration)
    else:
        result = analyze(data)
    result['wheels'] = calibration
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(1 if result['faults'] else 0)
