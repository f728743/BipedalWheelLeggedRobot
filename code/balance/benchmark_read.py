"""Приём журнала только от уже загруженного автономного теста ESP32-S3."""
import argparse
import csv
import io
import math
from pathlib import Path
import time
import serial
from serial.tools.list_ports import comports


def collect(port):
    with serial.Serial(port,115200,timeout=.5) as uart:
        time.sleep(3)
        uart.reset_input_buffer()
        uart.write(b'R')
        lines = []
        end = time.monotonic()+60
        while time.monotonic()<end:
            line = uart.readline().decode('ascii',errors='replace').strip()
            if line=='DONE':
                break
            if line and (lines or line.startswith('case_id,')):
                print(line,flush=True)
                lines.append(line)
        else:
            raise TimeoutError('Нет ответа DONE от теста')
    data = '\n'.join(lines)+'\n'
    rows = list(csv.DictReader(io.StringIO(data)))
    assert len(rows)==8
    for i,r in enumerate(rows):
        assert (int(r['case_id']),int(r['bits']),int(r['ticks']))==(i%4,64 if i<4 else 32,1000)
        assert len(r)==15 and all(math.isfinite(float(v)) and float(v)>=0 for v in r.values())
        assert 0<float(r['mean_us'])<=float(r['max_us'])
    return data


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
    data = collect(args.port)
    with args.output.open('x') as f:
        f.write(data)
