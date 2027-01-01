"""Приём TL1, TC1, TP1 или TB1 из stdin (синтетика) или с указанной ESP32-S3 (отдельный стенд)."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import struct
import sys
import zlib
import time

from can_events import EVENT, FOOTER, CAPACITY, split, inspect_events
from analyze import analyze, require, FRAME, END, SLOTS
import pulses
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


def download(uart, raw, repeat=False, baseline=False, events=False, phase=None, pcnt=None):
    require(pcnt is None or (pcnt in pulses.MODES and not baseline and not events), 'Профиль TP1')
    profile = b'TP1' if pcnt else b'TB1' if baseline else b'TC1' if events else b'TL1'
    require(phase is None or (profile == b'TC1' and phase in ('near', 'far')), 'Фаза только для TC1')
    if not repeat:
        uart.timeout = 3
        uart.reset_input_buffer()
        query = b'b' if baseline else b'c' if events else b'?'
        if pcnt:
            query = b'x' if pcnt == 'off' else b'y'
        if phase:
            query = b'p' if phase == 'near' else b'q'
        uart.write(query)
        require(uart.readline().strip() == b'PASSIVE '+profile, 'Профиль не подтверждён')
        uart.write(query.upper() if query != b'?' else b'T')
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
    elif events or pcnt:
        suffix = b' '+str(pulses.MODES.index(pcnt)).encode() if pcnt else b''
        match = re.fullmatch(profile+rb' ([0-9]{1,4}) ([0-9]{1,6})'+suffix, header)
        require(blocked and match and int(match[1]) <= SLOTS and int(match[2]) <= CAPACITY,
                f'Заголовок {profile!r} {header!r}')
        remaining = int(match[1])*FRAME.size+END.size+int(match[2])*EVENT.size+FOOTER.size
        if pcnt:
            remaining += int(match[1])*pulses.PULSE.size+pulses.TRAILER.size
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


def capture(directory, source, metadata, synthetic=False, baseline=False, events=False, phase=None, pcnt=None):
    require(sum(map(bool, (baseline, events, pcnt))) <= 1 and
            (pcnt is None or (pcnt in pulses.MODES and not phase)), "Выберите один профиль")
    directory.mkdir()
    if phase:
        metadata = dict(metadata, phase=phase)
    if pcnt:
        metadata = dict(metadata, twai=pcnt, pcnt_gpio=4, edge='falling', filter_ns=500)
    metadata = dict(metadata, utc=datetime.now(timezone.utc).isoformat(),
                    profile='TP1' if pcnt else 'TB1' if baseline else 'TC1' if events else 'TL1', synthetic=synthetic, knee_deg=75, motion_enabled=False,
                    period_us=5000, i2c_hz=400000, can_bps=500000)
    (directory/'session.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+'\n')
    for attempt in range(1 if synthetic else 2):
        path = directory/f'raw{attempt}.partial'
        try:
            with path.open('xb') as raw:
                if synthetic:
                    extra = CAPACITY*EVENT.size+FOOTER.size if events or pcnt else 0
                    if pcnt:
                        extra += SLOTS*pulses.PULSE.size+pulses.TRAILER.size
                    raw.write(source.read(SLOTS*FRAME.size+END.size+extra+1))
                else:
                    transfer = download(source, raw, repeat=bool(attempt), baseline=baseline, events=events, phase=phase, pcnt=pcnt)
                    if transfer:
                        (directory/f'transfer{attempt}.json').write_text(json.dumps(transfer)+'\n')
            data = path.read_bytes()
            if pcnt:
                data, event_info, pulse_info, tc_size = pulses.inspect(data, pcnt)
                lost = event_info['dropped']
            elif events:
                data, received, lost = split(data)
                event_info = inspect_events(data, received, lost)
            result = (baseline_report if baseline else analyze)(data)
            require(result['synthetic'] == synthetic, 'Не совпадает источник записи')
        except ValueError as exc:
            (directory/f'error{attempt}.txt').write_text(str(exc)+'\n')
            if synthetic or attempt or not path.stat().st_size:
                raise
            # Вторая полная копия без повторного запуска и склейки журналов.
            continue
        if events or pcnt:
            if pcnt:
                (directory/'pulses.json').write_text(json.dumps(pulse_info, indent=2)+'\n')
            with path.open('rb') as raw:
                raw.seek(len(data))
                (directory/'events.bin').write_bytes(raw.read(tc_size-len(data) if pcnt else -1))
                if pcnt:
                    (directory/'pulses.bin').write_bytes(raw.read())
            with path.open('r+b') as raw:
                raw.truncate(len(data))
            path.rename(directory/'run.bin')
            (directory/'events.json').write_text(json.dumps(event_info, indent=2)+'\n')
            result['events_dropped'] = lost
        else:
            path.rename(directory/'run.bin')
        (directory/'report.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Новый каталог серии')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--synthetic', action='store_true', help='Читать stdin без USB')
    mode.add_argument('--port', help='Порт USB–UART платы ESP32')
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument('--pcnt', choices=pulses.MODES, help='TP1, спады на GPIO4 без TWAI или с LISTEN_ONLY')
    profile.add_argument('--events', action='store_true', help='TC1, все принятые кадры CAN и TL1')
    profile.add_argument('--baseline', action='store_true', help='TB1, только измерение времени без кадров TL1')
    parser.add_argument('--serial', help='Ожидаемый серийный номер USB–UART')
    parser.add_argument('--commit', required=True, help='Версия генератора или прошивки')
    parser.add_argument('--notes', required=True, help='Условия, конфигурация и ссылки на снимки')
    args = parser.parse_args()
    meta = dict(commit=args.commit, notes=args.notes, port=args.port, serial=args.serial)
    if args.directory.exists():
        parser.error('Каталог уже существует')
    if args.synthetic:
        info = capture(args.directory, sys.stdin.buffer, meta, synthetic=True, baseline=args.baseline, events=args.events, pcnt=args.pcnt)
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
            info = capture(args.directory, uart, meta, baseline=args.baseline, events=args.events, pcnt=args.pcnt)
    print(args.directory, info['saved'], info['reasons'])
    raise SystemExit(1 if info['faults'] or info.get('events_dropped') else 0)
