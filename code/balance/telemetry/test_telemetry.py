"""Офлайн-проверки. Порт не открывается, pyserial не нужен."""
import csv
import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zlib

from analyze import analyze, FRAME, END, SLOTS, Source
from can_events import split, inspect_events
from capture import capture, download
from events.phase import measure
from wheels.inspect_log import inspect_log
from timing import baseline_report, compare, compare_sessions

GEN = Path(__file__).resolve().parents[1]/'cpp/build/synthetic'
SCENARIOS = {
    # Первая маска, годные срезы за 30 с после установки нуля.
    'normal': (0, 6000), 'optional': (0, 6000), 'missing': (512, 0),
    'imu': (1, 20), 'ready': (1, 20), 'jump': (1, 20), 'zero': (2, 0),
    'deadline': (4, 20), 'write': (4, 21), 'skip': (8, 20),
    'down': (16, 20), 'loss': (32, 20), 'nan': (64, 20), 'dlc': (576, 20),
    'axis': (128, 20), 'heartbeat': (256, 60), 'encoder': (512, 21),
    'overflow': (1024, 20)
}


def generate(mode):
    return subprocess.check_output([GEN, mode])


def patch(data, offset, **fields):
    # Намеренное искажение с верной CRC для проверки независимого пересчёта.
    blob = bytearray(data)
    for position, value in fields.values():
        struct.pack_into('<d', blob, offset+position, value)
    struct.pack_into('<I', blob, offset+FRAME.size-4, zlib.crc32(blob[offset:offset+FRAME.size-4]))
    return bytes(blob)


class Uart:
    def __init__(self, data):
        self.data = data
        self.commands = []

    def reset_input_buffer(self):
        pass

    def write(self, op):
        self.commands.append(op)
        if op == b'b':
            self.buffer = io.BytesIO(b'PASSIVE TB1\n')
        elif op == b'B':
            self.buffer = io.BytesIO(b'READY TB1\r\nTB1\r\n'+self.data[:-7])
        elif op == b'?':
            self.buffer = io.BytesIO(b'PASSIVE TL1\n')
        elif op == b'T':
            self.buffer = io.BytesIO(b'READY TL1\r\nTL1 6400\n'+self.data[:-7])
        elif op == b'D':
            header = b'TB1\n' if self.commands[0] == b'b' else b'TL1 6400\n'
            self.buffer = io.BytesIO(header+self.data)
        else:
            raise AssertionError(op)

    def readline(self):
        return self.buffer.readline()

    def read(self, n):
        return self.buffer.read(min(137, n))


class TestTelemetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clean = generate('normal')

    def test_events(self):
        tc = generate('tc')
        data, events, lost = split(tc)
        info = inspect_events(data, events, lost)
        self.assertEqual((info['hb63'], info['per_row63']), (640, {2: 320}))
        self.assertEqual(info['bus_update_rows_by_hb63'], {2: 80})
        self.assertEqual(info['short_interval63_us']['median'], 240)
        self.assertEqual(len(info['payloads63']), 2)
        with self.assertRaisesRegex(ValueError, 'CRC TC1'):
            split(tc[:-1]+bytes([tc[-1]^1]))
        with self.assertRaisesRegex(ValueError, 'Расхождение'):
            inspect_events(data, events[1:], lost)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/'events'
            result = capture(directory, io.BytesIO(tc), {}, synthetic=True, events=True)
            self.assertEqual(result['events_dropped'], 0)
            self.assertEqual((directory/'run.bin').read_bytes()+(directory/'events.bin').read_bytes(), tc)
            self.assertEqual(json.loads((directory/'events.json').read_text())['hb63'], 640)
        full = inspect_events(*split(generate('tc-full')))
        self.assertEqual((full['events'], full['dropped']), (131072, 4608))

    def test_tc1_recordings(self):
        for trial, count, lost, rows, invalid in [('idle', 640, 0, 6400, 8),
                                                  ('repeat', 2002, 27792, 459, 50)]:
            p = Path(__file__).parent/'events'/trial
            data = (p/'run.bin').read_bytes()+(p/'events.bin').read_bytes()
            info = inspect_events(*split(data))
            self.assertEqual((info['hb63'], info['dropped'], info['complete_rows']),
                             (count, lost, rows))
            self.assertEqual(info['invalid_imu'], invalid)
            self.assertEqual(info['invalid_imu_in_complete_rows'], 2 if lost else invalid)
            if lost:
                self.assertEqual(info['runs63'], {2: 12, 361: 5, 173: 1})
                self.assertEqual(info['bus_update_rows'], 6)

    def test_event_blocks(self):
        class Blocks(Uart):
            def write(self, op):
                if op == query:
                    reply = b'PASSIVE TC1\n'
                elif op == query.upper():
                    count = struct.unpack_from('<I', self.data, len(self.data)-12)[0]
                    reply = f'READY TC1\nTC1 6400 {count} BLOCK\n'.encode()
                else:
                    assert op[:1] == b'G'
                    i, = struct.unpack('<H', op[1:])
                    chunk = self.data[i*4096:(i+1)*4096]
                    reply = op[1:]+chunk+struct.pack('<I', zlib.crc32(chunk))
                self.buffer = io.BytesIO(reply)

            def read(self, n):
                return self.buffer.read(n)

        for mode, phase, query in [('tc', None, b'c'), ('tc-full', None, b'c'),
                                   ('tc-near', 'near', b'p'), ('tc-far', 'far', b'q')]:
            tc = generate(mode)
            dest = io.BytesIO()
            download(Blocks(tc), dest, events=True, phase=phase)
            self.assertEqual(dest.getvalue(), tc)

    def test_phase(self):
        for phase in ('near', 'far'):
            data = generate('tc-'+phase)
            result = measure(data, phase)
            self.assertEqual(result['invalid_imu'], 1)
            for key in ('planned', 'actual', 'planned_id1'):
                counts = result[key]
                self.assertEqual(counts['close'], 320 if phase == 'near' else 0)
                self.assertEqual(counts['other']+counts['close'], 6399)
                self.assertEqual(counts['failed_close'], int(phase == 'near'))
                self.assertEqual(counts['failed_other'], int(phase == 'far'))
            with self.assertRaisesRegex(ValueError, 'фаза'):
                measure(data, 'far' if phase == 'near' else 'near')

    def test_wheels_idle(self):
        for trial, errors, bad, median in [('idle', 0, 3, 495), ('idle-repeat', 80, 44, 245)]:
            data = (Path(__file__).parent/'wheels'/trial/'run.bin').read_bytes()
            info = inspect_log(data)
            self.assertEqual(info['saved'], SLOTS)
            self.assertEqual(info['pairs'], 320)
            self.assertEqual(info['wheel_rx_gap_us']['median'], median)
            self.assertEqual(info['can_counts']['bus_errors'], errors)
            self.assertEqual(info['invalid_imu'], bad)
            self.assertEqual(len(info['invalid_windows']), bad)
            for hb in info['nodes'].values():
                self.assertEqual(hb['states'], {1: 320})
                self.assertEqual(hb['errors'], {'0x0': 320})
            if errors:
                self.assertEqual(info['bus_update_gap_ticks'], {79: 2, 80: 75, 81: 2})
            else:
                self.assertEqual([w['nearest_rx_gap_us'] for w in info['invalid_windows']],
                                 [0, 0, 167])

    def test_wheels_off(self):
        data = (Path(__file__).parent/'wheels/off/run.bin').read_bytes()
        info = inspect_log(data)
        self.assertEqual(info['faults'], 768)
        self.assertEqual(info['invalid_imu'], 0)
        self.assertEqual(info['saved'], SLOTS)
        self.assertEqual(info['wheel_hb_ticks'], 0)
        self.assertEqual(info['bus_error_updates'], 0)
        self.assertEqual(info['pitch_checked'], 6000)

    def test_wheels(self):
        for trial, errors, bad, counts, coincident in [
                ('passive', 175, 50, [321, 320], 4), ('repeat', 0, 6, [320, 320], 6)]:
            data = (Path(__file__).parent/'wheels'/trial/'run.bin').read_bytes()
            info = inspect_log(data)
            self.assertFalse(info['synthetic'])
            self.assertEqual(info['can_counts']['bus_errors'], errors)
            self.assertEqual(info['invalid_imu'], bad)
            self.assertEqual(info['invalid_on_wheel_hb'], coincident)
            for node, count in enumerate(counts, 1):
                hb = info['nodes'][node]
                self.assertEqual(hb['states'], {8: count})
                self.assertEqual(hb['errors'], {'0x0': count})
                self.assertEqual(hb['received'], count)
            if errors:
                self.assertEqual(info['periodic_tail']['period_us'], 400000)
                self.assertEqual(info['periodic_tail']['updates'], 71)
            else:
                self.assertNotIn('periodic_tail', info)

    def test_scenarios(self):
        for mode, expected in SCENARIOS.items():
            with self.subTest(mode=mode):
                info = analyze(generate(mode))
                self.assertEqual((info['first'], info['inputs_ok']), expected)
                self.assertTrue(info['synthetic'])
                self.assertEqual(info['dropped'], 5980 if mode == 'overflow' else 0)
                self.assertEqual(info['skipped'], 2 if mode == 'skip' else 0)
                self.assertEqual(info['invalid_imu'], int(mode in ('imu', 'ready', 'jump')))
                self.assertEqual(info['late'], int(mode in ('deadline', 'write')))
                src = info['sources']
                if mode == 'axis':
                    self.assertEqual(info['first_axis_errors']['hb2'][0], 0x40000)
                    self.assertEqual(src['hb2']['between_snapshots'], 1)
                if mode == 'optional':
                    self.assertEqual(src['iq1']['absent'], SLOTS)
                if mode == 'normal':
                    self.assertEqual(info['pitch_checked'], 6000)
                    self.assertEqual(src['enc1']['received'], 6400)
                    self.assertEqual(src['enc2']['repeated'], 3200)
                    self.assertEqual(src['enc2']['age_us']['max'], 5321)
                    self.assertEqual(info['timing']['dt_us']['min'], 4997)
                    self.assertEqual(info['timing']['dt_us']['max'], 5001)

    def test_mini_vbus(self):
        row = dict(snapshot_us=1500, synthetic=0)
        Source().update(row, 'bus1', 1, 1200, struct.pack('<ff', 22.5, 0), None, None)
        self.assertEqual(row['bus1_V'], 22.5)
        self.assertIsNone(row['bus1_A'])

    def test_units(self):
        stream = io.StringIO()
        analyze(generate('overflow'), stream, {'enc1': (.08, 2.), 'enc2': (-.08, -2.)})
        rows = list(csv.DictReader(io.StringIO(stream.getvalue())))
        self.assertEqual(rows[399]['pitch_rad'], '')
        r = rows[400]
        self.assertGreater(int(r['start_us']), 2**32)
        self.assertAlmostEqual(float(r['pitch_rad']), .086938503, places=8)
        self.assertAlmostEqual(float(r['ay_m_s2']), 9.80665)
        self.assertAlmostEqual(float(r['gx_rad_s']), .021438, places=5)
        self.assertEqual(float(r['iq1_measured_A']), -.5)
        self.assertAlmostEqual(float(r['bus2_V']), 22.2, places=5)
        self.assertEqual(float(r['enc1_m']), .32)
        self.assertEqual(float(r['enc2_m_s']), .16)
        self.assertEqual(r['motion_enabled'], '0')
        self.assertEqual(rows[401]['enc2_seq'], r['enc2_seq'])

    def test_integrity(self):
        n = FRAME.size
        d = self.clean
        for bad in (d[:-1], d+b'!', d[n:], d[:n]+d[:n]+d[2*n:], d[n:2*n]+d[:n]+d[2*n:],
                    d[:86]+b'!'+d[87:], d[:-1]+bytes([d[-1]^1])):
            with self.assertRaises(ValueError):
                analyze(bad)
        with self.assertRaisesRegex(ValueError, 'Тангаж, такт 401'):
            analyze(patch(d, n*401, pitch=(56, .1234)))

    def test_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/'trial'
            capture(directory, io.BytesIO(self.clean), {}, True)
            self.assertEqual((directory/'run.bin').read_bytes(), self.clean)
            with self.assertRaises(FileExistsError):
                capture(directory, io.BytesIO(b''), {}, True)
            with self.assertRaises(ValueError):
                capture(Path(tmp)/'short', io.BytesIO(self.clean[:-10]), {}, True)
            self.assertTrue((Path(tmp)/'short/raw0.partial').exists())

    def test_timing(self):
        off = generate('tb:normal')
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/'off', Path(tmp)/'on'
            meta = dict(commit='test', serial=None)
            capture(a, io.BytesIO(off), meta, synthetic=True, baseline=True)
            capture(b, io.BytesIO(self.clean), meta, synthetic=True)
            delta = compare_sessions(a, b)
            self.assertEqual(delta['count'], 5999)
            for key, value in [('late_us', 0), ('read_us', 0), ('cost_us', 9)]:
                self.assertEqual(set(delta[key]['delta'].values()), {value})
            path = a/'session.json'
            path.write_text(path.read_text().replace('"test"', '"other"'))
            with self.assertRaisesRegex(ValueError, 'commit'):
                compare_sessions(a, b)
        for data in (off[:-1], off+b'!', off[:10]+b'!'+off[11:], self.clean):
            with self.assertRaises(ValueError):
                baseline_report(data)

    def test_timing_faults(self):
        for mode, (first, _) in SCENARIOS.items():
            if mode == 'overflow':
                continue
            with self.subTest(mode=mode):
                info = baseline_report(generate('tb:'+mode))
                self.assertEqual(info['first'], first)
                self.assertEqual(info['skipped'], 2 if mode == 'skip' else 0)
                self.assertEqual(info['late'], int(mode in ('deadline', 'write')))
        with self.assertRaisesRegex(ValueError, 'отказов'):
            compare(generate('tb:skip'), self.clean)

    def test_blocks(self):
        class Blocks(Uart):
            def write(self, op):
                if op == b'D':
                    self.buffer = io.BytesIO(b'TL1 6400 BLOCK\n')
                    return
                assert op[:1] == b'G'
                i, = struct.unpack('<H', op[1:])
                chunk = self.data[i*4096:(i+1)*4096]
                reply = op[1:]+chunk+struct.pack('<I', zlib.crc32(chunk))
                if i == 4:
                    self.commands.append(i)
                    if len(self.commands) == 1:
                        reply = reply[:-718]
                    elif len(self.commands) == 2:
                        reply = b'!!'+reply[2:]
                    elif len(self.commands) == 3:
                        reply = reply[:2]+b'!'+reply[3:]
                self.buffer = io.BytesIO(reply)

            def read(self, n):
                return self.buffer.read(n)

        dest = io.BytesIO()
        stats = download(Blocks(self.clean), dest, repeat=True)
        self.assertEqual(stats, dict(blocks=726, retries=[4, 4, 4]))
        self.assertEqual(dest.getvalue(), self.clean)
        with self.assertRaisesRegex(ValueError, 'блок 0'):
            download(Blocks(b''), io.BytesIO(), repeat=True)

    def test_buffered_download(self):
        class Sink(io.BytesIO):
            def write(self, data):
                # За всю передачу одна запись после исчерпания потока.
                if uart.buffer.read(1) or self.tell():
                    raise AssertionError('Запись до конца приёма UART')
                return super().write(data)

        uart = Uart(self.clean)
        dest = Sink()
        with self.assertRaisesRegex(ValueError, 'Не получено байт 7'):
            download(uart, dest)
        self.assertEqual(dest.getvalue(), self.clean[:-7])
        dest = Sink()
        download(uart, dest, repeat=True)
        self.assertEqual(dest.getvalue(), self.clean)

    def test_timing_download(self):
        data = bytearray(generate('tb:normal'))
        data[-END.size+28] = 0
        struct.pack_into('<I', data, len(data)-4, zlib.crc32(data[-END.size:-4]))
        uart = Uart(data)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/'retry'
            capture(directory, uart, {}, baseline=True)
            self.assertEqual(uart.commands, [b'b', b'B', b'D'])
            self.assertEqual((directory/'run.bin').read_bytes(), data)
        with self.assertRaisesRegex(ValueError, 'источники'):
            compare(data, self.clean)

    def test_serial_retry_without_hardware(self):
        # Эмулятор второго источника меняет метку синтетики только в памяти.
        data = bytearray(self.clean)
        for offset in range(0, FRAME.size*SLOTS, FRAME.size):
            data[offset+FRAME.size-24] &= ~8
            struct.pack_into('<I', data, offset+FRAME.size-4,
                             zlib.crc32(data[offset:offset+FRAME.size-4]))
        data[-END.size+28] = 0
        struct.pack_into('<I', data, len(data)-4, zlib.crc32(data[-END.size:-4]))
        uart = Uart(data)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)/'retry'
            capture(directory, uart, {})
            self.assertEqual(uart.commands, [b'?', b'T', b'D'])
            self.assertEqual((directory/'run.bin').read_bytes(), data)
            self.assertTrue((directory/'raw0.partial').exists())


if __name__ == '__main__':
    unittest.main()
