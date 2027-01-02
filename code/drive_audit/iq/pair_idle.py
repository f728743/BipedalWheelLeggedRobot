"""Две вывешенные Mini. Снять удержание по очереди, без повторного включения."""
from datetime import datetime
import json
from pathlib import Path
import sys
import time

from idle_read import BOARDS

ROOT = Path(__file__).resolve().parents[3]
OFFSETS = {'axis0.encoder.config.offset', 'axis0.encoder.config.offset_float'}


def reference(node):
    side = {1: 'left', 2: 'right'}[node]
    return json.loads((ROOT/'MotorConfig'/f'{side}_wheel_config.json').read_text())


def check_config(cfg, node):
    ref = reference(node)
    if (cfg.keys() != ref.keys() or cfg['axis0.config.can_node_id'] != node or
            any(cfg[k] != ref[k] for k in ref.keys()-OFFSETS)):
        raise ValueError(f'ID {node}: проверить снимок настроек')


def release(boards, read_config, folder):
    folder.mkdir()
    configs = {}
    start = time.monotonic()

    def save(filename, values):
        with (folder/filename).open('x') as out:
            json.dump(values, out, indent=2)
            out.write('\n')

    def check(stage, expected):
        failed = []
        for serial, (node, _) in BOARDS.items():
            b = boards[serial]
            if b is None or b.serial_number != int(serial, 16):
                raise ValueError(f'ID {node}: серийный номер')
            a = b.axis0
            c = a.controller
            row = dict(serial=serial, node=a.config.can_node_id, t=time.monotonic()-start,
                       state=a.current_state, errors=[a.error, a.motor.error, a.encoder.error, c.error],
                       pos=a.encoder.pos_estimate, vel=a.encoder.vel_estimate, vbus=b.vbus_voltage,
                       input_vel=c.input_vel, input_torque=c.input_torque)
            save(f'{stage}-{node}.json', row)
            print(stage, row, flush=True)
            if (row['node'] != node or row['state'] != expected[node-1] or
                    any(row['errors']) or row['input_vel'] or row['input_torque']):
                failed.append(str(node))
        # Сохранить оба последовательных чтения до выхода, не посылая команд.
        if failed:
            raise ValueError(f'ID {", ".join(failed)}: проверить состояние и ошибки')

    save('session.json', dict(date=datetime.now().astimezone().isoformat()))
    check('initial', (8, 8))
    for serial, (node, _) in BOARDS.items():
        cfg = read_config(boards[serial])
        save(f'before-{node}.json', cfg)
        check_config(cfg, node)
        configs[node] = cfg
    check('ready', (8, 8))
    for serial, (node, _) in BOARDS.items():
        boards[serial].axis0.requested_state = 1
        time.sleep(.12)
        check(f'released{node}', (1, 8) if node == 1 else (1, 1))
    time.sleep(.5)
    check('confirmed', (1, 1))
    for serial, (node, _) in BOARDS.items():
        cfg = read_config(boards[serial])
        save(f'after-{node}.json', cfg)
        if cfg != configs[node]:
            raise ValueError(f'ID {node}: изменились настройки')
    check('final', (1, 1))


if __name__ == '__main__' and sys.argv[1:] == ['--attended-idle']:
    import odrive
    from odrive.utils import backup_config
    devices = {s: odrive.find_any(serial_number=s, timeout=5) for s in BOARDS}
    release(devices, backup_config, Path(datetime.now().strftime('pair-%Y%m%d-%H%M%S')))
