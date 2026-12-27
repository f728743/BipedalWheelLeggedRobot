"""Приём журнала cycle с дозапросом из PSRAM по номеру такта."""
import argparse
import struct
import time
import zlib
from pathlib import Path

FRAME = struct.Struct('<I6h3d4HI')
COUNT = 100400
TAG = 0xc5000000


def decode(buf, records):
    while len(buf) >= FRAME.size:
        tag, = struct.unpack_from('<I', buf)
        if TAG <= tag < TAG + COUNT:
            chunk = bytes(buf[:FRAME.size])
            if zlib.crc32(chunk[:-4]) == FRAME.unpack(chunk)[-1]:
                records[tag - TAG] = chunk
                del buf[:FRAME.size]
                continue
        del buf[:1]


def capture(uart, dest):
    if dest.exists():
        raise FileExistsError(dest)
    with dest.with_suffix('.partial').open('xb') as raw:
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write(b'L')
        for prefix in (b'TEST 8 OK', b'ADDR 68 ', b'ADDR 69 ', b'READY 100400 CYCLE'):
            line = uart.readline().strip()
            print(line.decode(errors='replace'), flush=True)
            if not line.startswith(prefix):
                raise RuntimeError('Старт не подтверждён')
        uart.timeout = .5
        start = time.monotonic()
        records = {}
        buf = bytearray()
        last = 0
        while time.monotonic() - start < 550:
            data = uart.read(5200)
            raw.write(data)
            buf.extend(data)
            decode(buf, records)
            if len(records) >= last + 2000:
                last = len(records)
                print(last, round(time.monotonic()-start, 2), flush=True)
            if b'DONE ' in buf and buf.endswith(b'\n'):
                break
        print('До дозапроса', len(records), bytes(buf[-60:]), flush=True)
        recover(uart, records, raw)
        # Отдельная проверка дозапроса, даже если исходный поток пришёл целиком.
        probe = {}
        for i in [0, COUNT//2, COUNT-1]:
            uart.write(f'Q{i}\n'.encode())
            decode(bytearray(uart.read(FRAME.size)), probe)
        print('Совпало из PSRAM', sum(probe.get(i) == records[i]
                                       for i in [0, COUNT//2, COUNT-1]), flush=True)
    save(dest, records)


def recover(uart, records, raw):
    if not records:
        raise RuntimeError('Нет данных серии')
    uart.timeout = .3
    for _ in range(4):
        missing = [i for i in range(COUNT) if i not in records]
        if not missing:
            return
        print('Не хватает', len(missing), flush=True)
        for start in range(0, len(missing), 12):
            batch = missing[start:start+12]
            uart.write(''.join(f'Q{i}\n' for i in batch).encode())
            reply = uart.read(len(batch)*FRAME.size)
            raw.write(reply)
            decode(bytearray(reply), records)
            if not reply:
                time.sleep(.5)
                break
            if start % 1200 == 0:
                print('Получено', len(records), flush=True)
    if len(records) != COUNT:
        raise RuntimeError('Остались пропуски')


def resume(uart, dest):
    partial = dest.with_suffix('.partial')
    records = {}
    decode(bytearray(partial.read_bytes()), records)
    print('До восстановления', len(records), flush=True)
    # Откажемся от склейки при смене серии или сбросе платы.
    for i in (min(records), max(records)):
        for attempt in range(3):
            uart.reset_input_buffer()
            uart.write(f'Q{i}\n'.encode())
            reply = uart.read(FRAME.size)
            if reply == records[i]:
                print('Подтверждён кадр', i, flush=True)
                break
            print('Проверка PSRAM', i, attempt, reply.hex(), flush=True)
            time.sleep(.5)
        else:
            raise RuntimeError('Серия в PSRAM не подтверждена')
    with partial.open('ab') as raw:
        recover(uart, records, raw)
    save(dest, records)


def save(dest, records):
    with dest.open('xb') as f:
        for i in range(COUNT):
            f.write(records[i])


if __name__ == '__main__':
    import serial
    from serial.tools.list_ports import comports
    parser = argparse.ArgumentParser()
    parser.add_argument('port')
    parser.add_argument('serial')
    parser.add_argument('dest', type=Path)
    parser.add_argument('--resume', action='store_true',
                        help='Дозапрос из PSRAM без повторного запуска')
    args = parser.parse_args()
    if not any(p.device == args.port and p.serial_number == args.serial for p in comports()):
        raise SystemExit('Проверить порт')
    if args.resume:
        uart = serial.Serial(None, 115200, timeout=1)
        uart.dtr = uart.rts = False
        uart.port = args.port
        with uart:
            resume(uart, args.dest)
    else:
        with serial.Serial(args.port, 115200, timeout=5) as uart:
            capture(uart, args.dest)
