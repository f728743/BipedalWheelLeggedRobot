"""Стенд с двумя Mini в IDLE. Только временный период heartbeat виртуальной оси справа."""
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[2]/'drive_audit/iq'))
from pair_idle import BOARDS, check_config
from capture import capture
from can_events import split
from analyze import require
from wheels.inspect_log import inspect_log
from groups import groups

KEY = 'axis1.config.can_heartbeat_rate_ms'
RIGHT = '346437783235'
ESP = '5C36140830'


def save(path, data):
    with path.open('x') as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write('\n')


def verify(devices, read_config, root, phase, period, original=None):
    configs = {}
    for serial, (node, _) in BOARDS.items():
        b = devices[serial]
        require(b is not None and b.serial_number == int(serial, 16), 'Серийный номер')
        status = []
        for a in (b.axis0, b.axis1):
            status.append(dict(node=a.config.can_node_id, state=a.current_state,
                               errors=[a.error, a.motor.error, a.encoder.error, a.controller.error],
                               period=a.config.can_heartbeat_rate_ms))
        save(root/f'{phase}-{node}.json', dict(serial=serial, axes=status, vbus=b.vbus_voltage))
        for r, ident, expected in zip(status, (node, 63), (100, period if serial == RIGHT else 100)):
            require(r['node'] == ident and r['state'] == 1 and not any(r['errors'])
                    and r['period'] == expected, f'{phase} ID {ident}: проверить состояние {r}')
        cfg = read_config(b)
        if original is None:
            save(root/f'backup-{node}.json', cfg)
            check_config(cfg, node)
            require(cfg[KEY] == 100, 'Исходный период')
        else:
            expected = original[serial].copy()
            if serial == RIGHT:
                expected[KEY] = period
            if cfg != expected:
                save(root/f'{phase}-mismatch-{node}.json', cfg)
                raise ValueError(f'{phase}: изменилась конфигурация ID {node}')
        configs[serial] = cfg
    return configs


def experiment(devices, read_config, root, record):
    root.mkdir()
    original = verify(devices, read_config, root, 'initial', 100)
    right = devices[RIGHT].axis1.config
    record(root/'both', 100)
    verify(devices, read_config, root, 'before', 100, original)
    try:
        right.can_heartbeat_rate_ms = 0
        time.sleep(.25)
        verify(devices, read_config, root, 'muted', 0, original)
        print('ID 63 справа временно выключен, оба рабочих heartbeat 100 мс', flush=True)
        record(root/'single', 0)
        verify(devices, read_config, root, 'middle', 0, original)
        record(root/'single-repeat', 0)
        verify(devices, read_config, root, 'end', 0, original)
    finally:
        right.can_heartbeat_rate_ms = original[RIGHT][KEY]
        time.sleep(.25)
        verify(devices, read_config, root, 'restored', 100, original)
        print('Исходные настройки обеих Mini восстановлены и сверены', flush=True)
    record(root/'both-again', 100)
    verify(devices, read_config, root, 'final', 100, original)
    save(root/'complete.json', dict(verified=True, right_axis1_ms=[100, 0, 0, 100]))


def record_tc1(folder, period, *, phase=None, commit='c7d1bd9'):
    import serial
    from serial.tools.list_ports import comports
    port, = [p.device for p in comports() if p.serial_number == ESP and p.vid == 0x1a86 and p.pid == 0x55d3]
    uart = serial.Serial(None, 921600, timeout=3, write_timeout=2)
    uart.dtr = uart.rts = False
    uart.port = port
    meta = dict(commit=commit, port=port, serial=ESP, right_axis1_ms=period,
                notes='Две Mini в IDLE по USB. По данным владельца корпус закреплён под наклоном, колёса сняты. Приём CAN без команд.')
    print('Начало', folder, flush=True)
    with uart:
        time.sleep(3)
        info = capture(folder, uart, meta, events=True, phase=phase)
    data = (folder/'run.bin').read_bytes()
    wheels = inspect_log(data)
    save(folder/'wheels.json', wheels)
    events = json.loads((folder/'events.json').read_text())
    print(folder.name, 'hb63', events['hb63'], 'TWAI', events['bus_errors'],
          'IMU', events['invalid_imu'], 'lost', events['dropped'], flush=True)
    require(not info['events_dropped'] and info['saved'] == 6400, 'Неполная запись')
    tc = data+(folder/'events.bin').read_bytes()
    # До первого среза TL1 возможны два heartbeat одной оси. Проверяем каждый в TC1.
    _, frames, _ = split(tc)
    for node, hb in wheels['nodes'].items():
        packets = [p for _, ident, _, dlc, flags, p in frames
                   if ident == node*32+1 and dlc == 8 and not flags]
        require(len(packets) == hb['received'] >= 319 and
                all(p == bytes.fromhex('0000000001000000') for p in packets), 'Проверить рабочую ось')
    save(folder/'groups.json', groups(tc))


if __name__ == '__main__' and sys.argv[1:] == ['--attended-id63']:
    import odrive
    from odrive.utils import backup_config
    boards = {s: odrive.find_any(serial_number=s, timeout=5) for s in BOARDS}
    experiment(boards, backup_config, HERE/time.strftime('trial-%Y%m%d-%H%M%S'), record_tc1)
