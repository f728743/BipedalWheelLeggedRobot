"""TI1. Сравнение I²C и SPI по данным IMU и спадам RXD, без TWAI."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import struct
import time
import zlib

from analyze import SLOTS, PERIOD, require
from capture import read_block
from pulses import LIMIT, MISSING, delta, wire_fault

HEADER = struct.Struct('<4sIIIQ')
ROW = struct.Struct('<3Q4H4BIQ2H12hI')
SIZE = HEADER.size + SLOTS*ROW.size + 4
HZ = {'I': 400000, 'S': 4000000}
ESP = '5C36140830'
NATIVE = 'AC:A7:04:F2:72:40'


def esp_port(ports, offline):
    identity = (0x303a, 0x1001, NATIVE) if offline else (0x1a86, 0x55d3, ESP)
    matches = [p for p in ports if p.device.startswith('/dev/cu.') and
               (p.vid, p.pid, p.serial_number) == identity]
    require(len(matches) == 1, 'Нужен верхний USB у RGB' if offline else 'Нужен нижний USB у BOOT')
    return matches[0]


def compare(first, final):
    large = any(abs(a-b) > (2048 if j < 3 else 5243)
                for j, (a, b) in enumerate(zip(first, final)))
    a, b = struct.pack('>6h', *first), struct.pack('>6h', *final)
    positions = [j for j in range(12) if a != b and a == b[:j]+b[j+1:]+bytes(1)]
    return large, positions


def inspect(data, mode, synthetic=False):
    require(len(data) == SIZE and zlib.crc32(data[:-4]) == struct.unpack('<I', data[-4:])[0],
            'Длина или CRC TI1')
    tag, hz, count, source, origin = HEADER.unpack_from(data)
    require((tag, hz, count, source) == (b'TI01', HZ[mode], SLOTS, int(synthetic)), 'Профиль TI1')
    rows = list(ROW.iter_unpack(data[HEADER.size:-4]))
    groups = {}
    events = []
    edges = duration = peak = late = excluded = missing = 0

    def add(key):
        g = groups.setdefault(key, dict(ticks=0, failed=0, compared=0, changed=0, large=0, shifts=0))
        g['ticks'] += 1
        g['failed'] += int(failed)
        g['compared'] += int(not failed)
        g['changed'] += int(changed)
        g['large'] += int(large)
        g['shifts'] += int(bool(positions))

    for tick, row in enumerate(rows):
        t0, t1, t2, a, b, c, reserved = row[:7]
        number, tf, f, flags = row[11:15]
        first, final, status = row[15:21], row[21:27], row[27]
        due = origin + tick*PERIOD
        require(number == tick and not reserved and due <= t0 <= t1 <= t2 and t2 >= due+2000
                and (not tick or rows[tick-1][2] <= t0), f'Метки TI1 {tick}')
        reads = flags >> 13
        fault = wire_fault(row[7:11], flags)
        require(not (mode == 'S' and fault) and not flags & 0x1e20 and status < 256,
                'Флаги TI1')
        require((t0 <= tf <= t1 and status & 8 and not flags & 72) if reads else
                (not tf and not f and not status & 8 and flags in (8, 64)), 'Первый обмен')
        require(all(v < LIMIT or v == MISSING for v in (a, b, c, f)), 'PCNT')
        missing += (a, b, c, f).count(MISSING)
        failed = bool(flags & (8 | 64 | 128 | 256))
        require((failed or reads >= 2) and (not flags & 256 or reads == 7)
                and (failed or first == final or (reads >= 3 and flags & 16)), 'Пара TI1')
        large, positions = (False, []) if failed else compare(first, final)
        changed = not failed and first != final
        duration += t1-t0
        peak = max(peak, t1-t0)
        late += int(t2 >= due+PERIOD)
        actual = delta(a, b, t1-t0)
        fixed = delta(a, c, t2-t0) if t0-due <= 50 and t2-due <= 2050 else None
        initial = delta(a, f, tf-t0) if reads else None
        period = None
        if tick+1 < SLOTS:
            nxt = rows[tick+1]
            period = delta(a, nxt[3], nxt[0]-t0)
            if period is None:
                excluded += 1
            else:
                edges += period
        add('all')
        for name, value in (('actual', actual), ('fixed', fixed), ('initial', initial)):
            group = 'excluded' if value is None else 'active' if value else 'quiet'
            add(name+'_'+group)
            if period in (377, 378):
                add('dense_'+name+'_'+group)
        if failed or large or positions or flags & 7:
            events.append(dict(tick=tick, flags=flags & 8191, reads=reads, status=status,
                               wire=fault, first=first, last=final, shift_indices=positions,
                               large=large, initial=initial, actual=actual, fixed=fixed, period=period))
    return dict(mode=mode, synthetic=synthetic, hz=hz, sha256=sha256(data).hexdigest(),
                edges=edges, excluded_periods=excluded, missing=missing, late=late,
                mean_us=duration/SLOTS, peak_us=peak, groups=groups, events=events)


def download(uart, mode, repeat=False, startup=None, offline=False, powered=False):
    profile = (b'TI1A' if powered else b'TI1F') if offline else b'TI1'
    op = mode.encode()
    uart.timeout = 3
    if repeat:
        uart.write(b'D')
    else:
        uart.reset_input_buffer()
        uart.write(b'?')
        require(uart.readline().strip() == b'PASSIVE '+profile, f'Не подтверждён {profile!r}')
        uart.write(op)
        reply = uart.readline().strip()
        for _ in range(6):
            if startup is not None:
                startup.write(reply+b'\n')
                startup.flush()
            if not reply.startswith(b'SPI '):
                break
            reply = uart.readline().strip()
        require(reply == b'READY '+profile+b' '+op, f'Запуск TI1 {reply!r}')
        uart.timeout = 40
    reply = uart.readline().strip()
    require(reply == b'TI1 '+op+b' BLOCK', f'Ожидание TI1 {reply!r}')
    uart.timeout = 2
    retries = []
    raw = b''.join(read_block(uart, offset//4096, min(SIZE-offset, 4096), retries)
                   for offset in range(0, SIZE, 4096))
    return raw, retries


def save(path, obj):
    with path.open('x') as out:
        json.dump(obj, out, indent=2)
        out.write('\n')


def record(folder, mode, commit, powered, offline=False):
    import serial
    from serial.tools.list_ports import comports
    port = esp_port(comports(), offline)
    folder.mkdir()
    save(folder/'session.json', dict(utc=datetime.now(timezone.utc).isoformat(), serial=port.serial_number,
         mode=mode, commit=commit, offline=offline, mini_power=powered, twai=False, period_us=PERIOD, hz=HZ[mode]))
    uart = serial.Serial(None, 921600, timeout=3, write_timeout=2)
    uart.dtr = uart.rts = False
    uart.port = port.device
    with uart:
        time.sleep(3)
        print(folder, 'выгрузка' if offline else 'старт', flush=True)
        with (folder/'startup.txt').open('xb') as startup:
            data, retries = download(uart, mode, startup=startup, offline=offline, powered=powered)
        (folder/'run.bin').write_bytes(data)
        report = inspect(data, mode)
        save(folder/'report.json', report)
        copy, again = download(uart, mode, True)
        save(folder/'repeat.json', dict(equal=data == copy, retries=retries, repeat_retries=again,
                                        sha256=sha256(copy).hexdigest()))
        require(data == copy, 'Повтор D отличается')
    print(mode, report['groups']['all'], 'спады', report['edges'], 'пик', report['peak_us'], flush=True)
    require(not report['missing'] and not report['excluded_periods'] and not report['late']
            and bool(report['edges']) == powered, 'Проверить время и активность RXD')


def run(root, commit, powered):
    root.mkdir()
    if powered:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent/'events'))
        from compare63 import BOARDS, verify
        import odrive
        from odrive.utils import backup_config
        boards = {s: odrive.find_any(serial_number=s, timeout=5) for s in BOARDS}
        original = verify(boards, backup_config, root, 'initial', 100)
    # На стенде SPI после I²C возвращал ff. Начинать с холодного старта IMU.
    for mode in ('S', 'I'):
        try:
            record(root/mode, mode, commit, powered)
        finally:
            if powered:
                verify(boards, backup_config, root, 'after'+mode, 100, original)
                print('Обе Mini в IDLE, настройки совпали', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--mini-power-off', metavar='COMMIT')
    action.add_argument('--attended-idle', metavar='COMMIT')
    action.add_argument('--read-offline-control', metavar='COMMIT',
                        help='Выгрузить TI1F при отключённых батарее и Mini')
    action.add_argument('--read-offline-idle', metavar='COMMIT',
                        help='Выгрузить TI1A после отключения батареи')
    args = parser.parse_args()
    if args.read_offline_control or args.read_offline_idle:
        args.folder.mkdir()
        errors = []
        for mode in ('S', 'I'):
            try:
                record(args.folder/mode, mode, args.read_offline_control or args.read_offline_idle,
                       bool(args.read_offline_idle), offline=True)
            except ValueError as exc:
                errors.append(f'{mode} {exc}')
        require(not errors, ', '.join(errors))
        raise SystemExit(0)
    if args.mini_power_off or args.attended_idle:
        run(args.folder, args.mini_power_off or args.attended_idle, bool(args.attended_idle))
    else:
        for mode in HZ:
            folder = args.folder/mode
            r = inspect((folder/'run.bin').read_bytes(), mode)
            repeat = json.loads((folder/'repeat.json').read_text())
            require(repeat['equal'] and repeat['sha256'] == r['sha256'] and
                    json.loads((folder/'report.json').read_text()) == json.loads(json.dumps(r)),
                    'Отчёт или повтор не совпадает')
            print(mode, r['edges'], r['mean_us'], r['peak_us'], json.dumps(r['groups'], indent=2))
