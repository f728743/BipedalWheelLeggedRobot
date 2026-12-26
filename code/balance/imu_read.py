"""Запрос одной серии у автономного теста imu по USB–UART."""
import argparse
import time
import serial
from serial.tools.list_ports import comports
from pathlib import Path


def capture(port):
    with serial.Serial(port,115200,timeout=1) as uart:
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write(b'I')
        end = time.monotonic()+70
        rows = []
        axis = None
        pending = bytearray()
        while time.monotonic()<end:
            pending.extend(uart.readline())
            if not pending.endswith(b'\n'):
                continue
            line = pending.decode('ascii',errors='replace').strip()
            pending.clear()
            if line.startswith('ERROR'):
                raise RuntimeError(line)
            if line.startswith('ICM 47 axis='):
                axis = int(line.split('=')[1])
                print(line,flush=True)
            elif line=='DONE':
                break
            elif line and axis is not None:
                rows.append(line)
        else:
            raise TimeoutError('Нет DONE')
    if axis not in range(3) or len(rows)!=3001 or not rows[0].startswith('tick,'):
        raise ValueError('Неполная серия')
    for i,line in enumerate(rows[1:]):
        fields = line.split(',')
        if len(fields)!=14 or int(fields[0])!=i:
            raise ValueError(line)
        list(map(float,fields))
    return ''.join(f'{r},{axis if i else "axis"}\n' for i,r in enumerate(rows))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port')
    parser.add_argument('usb_serial')
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    if not any(p.device==args.port and p.serial_number==args.usb_serial for p in comports()):
        raise SystemExit('Порт или серийный номер не совпадает')
    if args.output.exists():
        raise SystemExit('Файл уже существует')
    data = capture(args.port)
    with args.output.open('x') as f:
        f.write(data)
