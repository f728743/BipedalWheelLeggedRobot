"""Два контрольных окна TP1 от USB. Только после подтверждения снятия питания Mini."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze import require
from capture import capture, download
from pulses import MODES, inspect

ESP = '5C36140830'


def save(path, data):
    with path.open('x') as out:
        json.dump(data, out, indent=2)
        out.write('\n')


def payload(folder):
    return b''.join((folder/name).read_bytes() for name in ('run.bin', 'events.bin', 'pulses.bin'))


def record(folder, mode, commit):
    import serial
    from serial.tools.list_ports import comports
    usb = [p for p in comports() if p.vid is not None]
    require(len(usb) == 1 and (usb[0].serial_number, usb[0].vid, usb[0].pid) == (ESP, 0x1a86, 0x55d3),
            'Ожидался только USB–UART ESP32-S3')
    uart = serial.Serial(None, 921600, timeout=3, write_timeout=2)
    uart.dtr = uart.rts = False
    uart.port = usb[0].device
    meta = dict(commit=commit, serial=ESP, port=uart.port, mini_power=False,
                notes='Контроль TP1 от USB. Владелец подтвердил снятие питания Mini. '
                      'Корпус закреплён под наклоном, колёса сняты, колени 75°.')
    with uart:
        time.sleep(3)
        print(mode, 'старт', flush=True)
        report = capture(folder, uart, meta, pcnt=mode)
        original = payload(folder)
        print(mode, 'принято', report['saved'], 'IMU', report['invalid_imu'],
              'пик TL1', report['peak_us'], 'мкс. Повтор D', flush=True)
        copy = io.BytesIO()
        stats = download(uart, copy, repeat=True, pcnt=mode)
        equal = copy.getvalue() == original
        save(folder/'repeat.json', dict(**stats, equal=equal, sha256=hashlib.sha256(copy.getvalue()).hexdigest()))
        require(equal, 'Повтор D отличается')
    _, events, pulses, _ = inspect(original, mode)
    print(mode, 'спады', pulses['edges'], 'кадры', events['total'], 'повтор совпал', flush=True)
    require(not events['total'], 'Обнаружены кадры CAN. Проверить питание и состав сети')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--commit', required=True, help='Версия приложения на ESP32')
    parser.add_argument('--mini-power-off', action='store_true', required=True)
    args = parser.parse_args()
    args.folder.mkdir()
    for mode in MODES:
        record(args.folder/mode, mode, args.commit)
