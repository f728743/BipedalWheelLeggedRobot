"""Приём TL1 или TB1 из stdin (синтетика) или с указанной ESP32-S3 (отдельный стенд)."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import struct
import sys
import zlib
import time

from analyze import analyze, require, FRAME, END, SLOTS
from timing import baseline_report, TRACE_SIZE


def read_block(uart, index, size, retries):
    number = struct.pack('<H', index)
    for attempt in range(4):
        if attempt:
            retries.append(index)
            uart.reset_input_buffer()
        uart.write(b'G'+number)
        reply = uart.read(size+6)
        if (len(reply) == size+6 and reply[:2] == number and
                zlib.crc32(reply[2:-4]) == struct.unpack_from('<I', reply, size+2)[0]):
            return reply[2:-4]
    raise ValueError(f'Не удалось получить блок {index}')


def download(uart, raw, repeat=False, baseline=False):
    profile = b'TB1' if baseline else b'TL1'
    if not repeat:
        uart.timeout = 3
        uart.reset_input_buffer()
        uart.write(b'b' if baseline else b'?')
        require(uart.readline().strip() == b'PASSIVE '+profile, 'Профиль не подтверждён')
        uart.write(b'B' if baseline else b'T')
        reply = uart.readline().strip()
        require(reply == b'READY '+profile, f'Ошибка запуска {reply!r}')
        uart.timeout = 45
    else:
        uart.timeout = 3
        uart.reset_input_buffer()
        uart.write(b'D')
    header = uart.readline().strip()
    blocked = header.endswith(b' BLOCK')
    if blocked:
        header = header[:-6]
    if baseline:
        require(header == profile, f'Не получена трасса TB1 {header!r}')
        remaining = TRACE_SIZE
    else:
        match = re.fullmatch(rb'TL1 (\d{1,4})', header)
        require(match and int(match[1]) <= SLOTS, f'Не получен размер серии {header!r}')
        remaining = int(match[1])*FRAME.size+END.size
    if blocked:
        uart.timeout = .5
        retries = []
        for index, offset in enumerate(range(0, remaining, 4096)):
            raw.write(read_block(uart, index, min(4096, remaining-offset), retries))
        return dict(blocks=index+1, retries=retries)
    uart.timeout = 2
    deadline = time.monotonic()+70
    # Совместимость с непрерывной выгрузкой в первой версии прошивки.
    payload = bytearray()
    try:
        while remaining and time.monotonic() < deadline:
            chunk = uart.read(min(remaining, 16384))
            if not chunk:
                break
            payload.extend(chunk)
            remaining -= len(chunk)
    finally:
        raw.write(payload)
    require(not remaining, f'Не получено байт {remaining}')


def capture(directory, source, metadata, synthetic=False, baseline=False):
    directory.mkdir()
    metadata = dict(metadata, utc=datetime.now(timezone.utc).isoformat(),
                    profile='TB1' if baseline else 'TL1', synthetic=synthetic, knee_deg=75, motion_enabled=False,
                    period_us=5000, i2c_hz=400000, can_bps=500000)
    (directory/'session.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+'\n')
    for attempt in range(1 if synthetic else 2):
        path = directory/f'raw{attempt}.partial'
        try:
            with path.open('xb') as raw:
                if synthetic:
                    raw.write(source.read(SLOTS*FRAME.size+END.size+1))
                else:
                    transfer = download(source, raw, repeat=bool(attempt), baseline=baseline)
                    if transfer:
                        (directory/f'transfer{attempt}.json').write_text(json.dumps(transfer)+'\n')
            result = (baseline_report if baseline else analyze)(path.read_bytes())
            require(result['synthetic'] == synthetic, 'Не совпадает источник записи')
        except ValueError as exc:
            (directory/f'error{attempt}.txt').write_text(str(exc)+'\n')
            if synthetic or attempt or not path.stat().st_size:
                raise
            # Вторая полная копия без повторного запуска и склейки журналов.
            continue
        path.rename(directory/'run.bin')
        (directory/'report.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Новый каталог серии')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--synthetic', action='store_true', help='Читать stdin без USB')
    mode.add_argument('--port', help='Только для будущего стенда')
    parser.add_argument('--baseline', action='store_true', help='TB1, только измерение времени без кадров TL1')
    parser.add_argument('--serial', help='Ожидаемый серийный номер USB–UART')
    parser.add_argument('--commit', required=True, help='Версия генератора или прошивки')
    parser.add_argument('--notes', required=True, help='Условия, конфигурация и ссылки на снимки')
    args = parser.parse_args()
    meta = dict(commit=args.commit, notes=args.notes, port=args.port, serial=args.serial)
    if args.directory.exists():
        parser.error('Каталог уже существует')
    if args.synthetic:
        info = capture(args.directory, sys.stdin.buffer, meta, synthetic=True, baseline=args.baseline)
    else:
        if not args.serial:
            parser.error('Укажите --serial')
        import serial
        from serial.tools.list_ports import comports
        if not any(p.device == args.port and p.serial_number == args.serial for p in comports()):
            parser.error('Порт и серийный номер не совпадают')
        uart = serial.Serial(None, 921600, timeout=3, write_timeout=2)
        uart.dtr = uart.rts = False
        uart.port = args.port
        with uart:
            time.sleep(3)
            info = capture(args.directory, uart, meta, baseline=args.baseline)
    print(args.directory, info['saved'], info['reasons'])
    raise SystemExit(1 if info['faults'] else 0)
