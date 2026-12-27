"""Приём журнала cycle с дозапросом из PSRAM по номеру такта."""
import argparse
import re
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
                index = tag - TAG
                if index in records and records[index] != chunk:
                    raise ValueError(f'Конфликт данных для кадра {index}')
                records[index] = chunk
                del buf[:FRAME.size]
                continue
        del buf[:1]


TEMP = struct.Struct(f'<{COUNT//200}hI')


def read_temperature(uart, dest):
    uart.timeout = 1
    for _ in range(3):
        uart.reset_input_buffer()
        uart.write(b'J')
        data = uart.read(TEMP.size)
        if len(data) == TEMP.size and zlib.crc32(data[:-4]) == TEMP.unpack(data)[-1]:
            with dest.with_suffix('.temp').open('xb') as f:
                f.write(data)
            print('TEMP CRC OK', TEMP.unpack(data)[:-1].count(-32768), 'invalid')
            return
    raise RuntimeError('Не получен журнал температуры')


def capture(uart, dest, rest=False):
    if dest.exists():
        raise FileExistsError(dest)
    with dest.with_suffix('.partial').open('xb') as raw:
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write(b'R' if rest else b'L')
        def line():
            value = uart.readline().strip()
            print(value.decode(errors='replace'), flush=True)
            return value

        if line() != b'TEST 8 OK':
            raise RuntimeError('Самопроверка не подтверждена')
        # Как в wire_imu.hpp, допускаем один ICM на 0x68 или 0x69.
        found = 0
        for address in (b'68', b'69'):
            reply = line()
            if reply == b'ADDR ' + address + b' ok=1 id=47':
                found += 1
            elif reply != b'ADDR ' + address + b' ok=0 id=00':
                raise RuntimeError('Старт не подтверждён')
        mode = 'REST' if rest else 'CYCLE'
        if found != 1 or line() != f'READY {COUNT} {mode}'.encode():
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
            if re.fullmatch(rb'DONE [0-9]+ [0-9]+\r?\n', buf):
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
    if not records:
        raise RuntimeError('Нет данных серии')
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
    parser.add_argument('--rest', action='store_true',
                        help='Профиль rest, отдельный файл .temp с температурой')
    args = parser.parse_args()
    if args.rest and (args.dest.suffix == '.temp' or args.dest.with_suffix('.temp').exists()):
        raise SystemExit('Файл температуры уже существует')
    if args.dest.suffix == '.partial' or args.dest.exists():
        raise SystemExit('Укажите новое имя журнала, отличное от .partial')
    if not args.resume and args.dest.with_suffix('.partial').exists():
        raise SystemExit('Незавершённый журнал уже существует')
    if not any(p.device == args.port and p.serial_number == args.serial for p in comports()):
        raise SystemExit('Проверить порт')
    if args.resume:
        uart = serial.Serial(None, 115200, timeout=1)
        uart.dtr = uart.rts = False
        uart.port = args.port
        with uart:
            resume(uart, args.dest)
            if args.rest:
                read_temperature(uart, args.dest)
    else:
        with serial.Serial(args.port, 115200, timeout=5) as uart:
            capture(uart, args.dest, args.rest)
            if args.rest:
                read_temperature(uart, args.dest)
