"""Приём 100 000 двоичных кадров с проверкой CRC и дозапросом из PSRAM."""
import argparse
import struct
import time
import zlib
from pathlib import Path
import serial
from serial.tools.list_ports import comports

frame = struct.Struct('<II12hIHBBI')
magic = b'IUMS'
count = 100000


def decode(buffer, records, frame=frame):
    while len(buffer)>=frame.size:
        if not buffer.startswith(magic):
            del buffer[:1]
            continue
        chunk = bytes(buffer[:frame.size])
        values = frame.unpack(chunk)
        n = values[1]
        if n>=count or zlib.crc32(chunk[:-4])!=values[-1]:
            del buffer[:1]
            continue
        records[n] = chunk
        del buffer[:frame.size]


def capture(uart, dest, mode="S"):
    frame = struct.Struct('<II12hIHBB'+('H6B' if mode in 'FBC' else '')+'I')
    time.sleep(3)
    uart.reset_input_buffer()
    modes={'W':' I2C','S':'','5':' 500000','1':' 1000000','2':' 2000000','8':' 8000000','F':' FIFO','B':' SINGLE','C':' BYTE'}
    uart.write(mode.encode())
    if mode=='W':
        for _ in range(2):
            line=uart.readline().strip()
            print(line,flush=True)
            if not line.startswith(b'ADDR '):
                raise RuntimeError('Ошибка проверки адресов I²C')
    if uart.readline().strip()!=('READY 100000'+modes[mode]).encode():
        raise RuntimeError('Нет подтверждения старта')
    uart.timeout=.5
    start=time.monotonic()
    records={}
    buf=bytearray()
    last=0
    with dest.with_suffix('.partial').open('xb') as f:
        while time.monotonic()-start<550:
            data=uart.read(4400)
            f.write(data)
            buf.extend(data)
            decode(buf,records,frame)
            if len(records)>=last+2000:
                last=len(records)
                print(last,round(time.monotonic()-start,2),flush=True)
            if buf.endswith((b'DONE\r\n', b'DONE\n')) or len(records)==count:
                break
        print('Принято до дозапроса',len(records),flush=True)
        if len(records)<90000:
            raise RuntimeError('Проверить транспорт')
        for n in range(count):
            for attempt in range(3):
                if n in records:
                    break
                uart.write(f'Q{n}\n'.encode())
                reply=uart.read(frame.size)
                f.write(reply)
                decode(bytearray(reply),records,frame)
            if n not in records:
                raise RuntimeError(n)
    with dest.open('xb') as f:
        for i in range(count):
            f.write(records[i])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('port')
    parser.add_argument('serial')
    parser.add_argument('dest',type=Path)
    parser.add_argument('--mode',choices=list('S5128FBCW'),default='S')
    args=parser.parse_args()
    if not any(p.device==args.port and p.serial_number==args.serial for p in comports()):
        raise SystemExit('Проверить порт')
    if args.dest.exists() or args.dest.with_suffix('.partial').exists():
        raise SystemExit('Файл уже существует')
    with serial.Serial(args.port,115200,timeout=4) as uart:
        capture(uart,args.dest,args.mode)
