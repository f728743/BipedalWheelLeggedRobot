"""Проверка короткого прогона на ESP32. Проверяем CRC каждой строки."""
import argparse
from pathlib import Path
import struct
import time
import zlib

row = struct.Struct('<12hIHBB7dII')


def unpack(payload):
    if len(payload)!=row.size*3000:
        raise ValueError('Неполная серия')
    for pos in range(0,len(payload),row.size):
        chunk=payload[pos:pos+row.size]
        values=row.unpack(chunk)
        if zlib.crc32(chunk[:-4])!=values[-1]:
            raise ValueError(f'CRC строки {pos//row.size}')
        yield values[:-1]


def capture(port):
    import serial
    with serial.Serial(port,115200,timeout=25) as uart:
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write(b'T')
        status=uart.readline().strip()
        if status!=b'TILT':
            raise RuntimeError(status)
        uart.timeout=60
        payload=uart.read(row.size*3000)
        if uart.readline().strip()!=b'DONE':
            raise ValueError('Нет признака завершения')
        list(unpack(payload))
        return payload


if __name__=='__main__':
    from serial.tools.list_ports import comports
    parser=argparse.ArgumentParser()
    parser.add_argument('port')
    parser.add_argument('serial')
    parser.add_argument('dest',type=Path)
    args=parser.parse_args()
    if not any(p.device==args.port and p.serial_number==args.serial for p in comports()):
        raise SystemExit('Проверить порт')
    if args.dest.exists():
        raise SystemExit('Файл уже существует')
    data=capture(args.port)
    with args.dest.open('xb') as f:
        f.write(data)
    print('Проверено кадров',len(data)//row.size)
