"""Пассивная серия TP1 с двумя Mini в IDLE. По умолчанию анализируем файлы."""
import argparse
import json
from pathlib import Path
import time

from compare63 import BOARDS, ESP, save, verify
from analyze import SLOTS, analyze, require
from can_events import split
from capture import capture
from pulses import inspect

HERE = Path(__file__).resolve().parent
ORDER = ('listen', 'off', 'off', 'listen')
ROUTING_ORDER = ('off',) * 3


def load(path):
    return json.loads(path.read_text())


def order_for(root):
    path = root/'routing.json'
    if not path.exists():
        return ORDER
    meta = load(path)
    require(meta['layout'] in ('A', 'B') and tuple(meta['order']) == ROUTING_ORDER, 'Условия укладки')
    return ROUTING_ORDER


def measure(folder, mode):
    meta = load(folder/'session.json')
    require(meta['profile'] == 'TP1' and meta['twai'] == mode and meta['serial'] == ESP
            and not meta['synthetic'] and not meta['motion_enabled'], 'Условия TP1')
    data = b''.join((folder/name).read_bytes() for name in ('run.bin', 'events.bin', 'pulses.bin'))
    tl, events, pcnt, cut = inspect(data, mode)
    report = analyze(tl)
    require(not report['synthetic'] and not events['dropped'] and report['saved'] == SLOTS
            and not report['inputs_ok'] and not report['first_axis_errors'], 'Проверить запись TP1')
    require(pcnt['edges'] > 0 and not pcnt['missing_samples'], 'Проверить активность GPIO4')
    counts = {}
    if mode == 'listen':
        _, frames, _ = split(data[:cut])
        require(not report['faults'] & (16 | 64 | 128) and not report['can_counts']['missed']
                and not report['can_counts']['overrun'], 'Проверить приём TWAI')
        for node in (1, 2):
            packets = [p for _, ident, _, dlc, flags, p in frames
                       if ident == node*32+1 and dlc == 8 and not flags]
            require(len(packets) >= 319 and all(p == bytes.fromhex('0000000001000000') for p in packets),
                    f'Проверить heartbeat ID {node}')
            counts[str(node)] = len(packets)
        counts['63'] = events['hb63']
    return dict(mode=mode, saved=report['saved'], late=report['late'], peak_us=report['peak_us'],
                heartbeat=counts or None, bus_errors=events['bus_errors'] if counts else None,
                **{k:pcnt[k] for k in ('edges', 'active_periods', 'longest_active_run', 'edges_per_period',
                                      'invalid_imu', 'wire_stages', 'fixed', 'actual', 'period')})


def record(folder, mode, commit):
    import serial
    from serial.tools.list_ports import comports
    port, = [p.device for p in comports() if p.serial_number == ESP and p.vid == 0x1a86 and p.pid == 0x55d3]
    uart = serial.Serial(None, 921600, timeout=3, write_timeout=2)
    uart.dtr = uart.rts = False
    uart.port = port
    meta = dict(commit=commit, serial=ESP, port=port, mini_power=True,
                notes='Две Mini в IDLE по USB, период heartbeat 100 мс. Корпус закреплён под наклоном, колёса сняты.')
    print('Начало', folder, flush=True)
    with uart:
        time.sleep(3)
        capture(folder, uart, meta, pcnt=mode)


def run(root, boards, read_config, commit, *, routing=None):
    root.mkdir()
    if routing:
        save(root/'routing.json', dict(layout=routing, order=ROUTING_ORDER))
    original = verify(boards, read_config, root, 'initial', 100)
    results = []
    for i, mode in enumerate(ROUTING_ORDER if routing else ORDER, 1):
        folder = root/f'{i}-{mode}'
        try:
            record(folder, mode, commit)
        finally:
            verify(boards, read_config, root, f'after{i}', 100, original)
        result = measure(folder, mode)
        print(i, 'IDLE, настройки совпали', result, flush=True)
        results.append(result)
    save(root/'summary.json', results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--attended-idle-tp1', metavar='FIRMWARE_COMMIT')
    source.add_argument('--folder', type=Path)
    parser.add_argument('--routing', choices=('A', 'B'), help='Укладка жгута, три записи без TWAI')
    args = parser.parse_args()
    if args.folder:
        if args.routing:
            parser.error('При разборе укладку читаем из каталога')
        order = order_for(args.folder)
        print(json.dumps([measure(args.folder/f'{i}-{m}', m) for i,m in enumerate(order, 1)], indent=2))
    else:
        import odrive
        from odrive.utils import backup_config
        boards = {s: odrive.find_any(serial_number=s, timeout=5) for s in BOARDS}
        run(HERE/time.strftime('pcnt-%Y%m%d-%H%M%S'), boards, backup_config, args.attended_idle_tp1,
            routing=args.routing)
