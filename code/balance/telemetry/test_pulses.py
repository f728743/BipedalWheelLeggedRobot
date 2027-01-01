"""TP1 на Mac. Виртуальные часы, Wire, GPIO4, TWAI и приём по блокам без USB."""
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

from analyze import analyze, validate
from capture import capture, download
from pulses import delta, inspect, unpack, PULSE, TRAILER

GEN = Path(__file__).resolve().parents[1]/'cpp/build/synthetic-pulses'


def generate(name):
    return subprocess.check_output([GEN, name])


class Blocks:
    def __init__(self, data, mode):
        self.data = data
        self.query = b'x' if mode == 'off' else b'y'
        self.header = f'TP1 6400 {0 if mode == "off" else 320} {int(mode=="listen")} BLOCK\n'.encode()
        self.corrupt = True

    def reset_input_buffer(self):
        pass

    def write(self, op):
        if op == self.query:
            reply = b'PASSIVE TP1\n'
        elif op == self.query.upper():
            reply = b'READY TP1\n'+self.header
        elif op == b'D':
            reply = self.header
        else:
            assert op[:1] == b'G'
            i, = struct.unpack('<H', op[1:])
            chunk = self.data[i*4096:(i+1)*4096]
            reply = op[1:]+chunk+struct.pack('<I', zlib.crc32(chunk))
            if self.corrupt and i == 740:
                self.corrupt = False
                reply = reply[:-1]
        self.buffer = io.BytesIO(reply)

    def readline(self):
        return self.buffer.readline()

    def read(self, n):
        return self.buffer.read(n)


class TestPulses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.off, cls.listen = generate('off'), generate('listen')

    def test_matched(self):
        a, ev_a, x, _ = inspect(self.off, 'off')
        b, ev_b, y, _ = inspect(self.listen, 'listen')
        self.assertEqual((ev_a['total'], ev_b['total']), (0, 320))
        self.assertEqual((analyze(a)['first'], analyze(b)['first']), (16, 1))
        self.assertEqual(dict(x, twai='listen'), y)
        self.assertEqual((x['edges'], x['wraps'], x['active_periods'], x['longest_active_run']),
                         (4060*80, 11, 23*80, 21))
        self.assertEqual(x['fixed'], dict(active=1760, quiet=4640, failed_active=5, failed_quiet=1,
                                          excluded=0, failed_excluded=0))
        self.assertEqual(x['period']['quiet'], 6399-1840)
        self.assertEqual(x['actual']['failed_active'], 3)
        self.assertEqual(x['wire_stages'], dict(write=1, endTransmission=1, requestFrom=2, readBytes=1))
        self.assertEqual([f['tick'] for f in x['failures']], [1, 2, 3, 4, 30, 40])
        self.assertIsNone(x['failures'][4]['wire'])  # DATA_RDY=0
        self.assertEqual(x['failures'][5]['wire'], dict(register='0x1f', attempt=2, stage='requestFrom',
                                                        expected=12, result=0))

    def test_quiet(self):
        tl, ev, p, _ = inspect(generate('quiet'), 'off')
        self.assertEqual((p['edges'], p['invalid_imu'], p['fixed']['quiet']), (0, 0, 6400))
        self.assertEqual((ev['total'], analyze(tl)['inputs_ok']), (0, 0))

    def test_exclusions(self):
        tl, _, p, _ = inspect(generate('gaps'), 'off')
        self.assertEqual(analyze(tl)['skipped'], 2)
        self.assertEqual((p['missing_samples'], p['excluded_periods']), (3, 3))
        self.assertEqual((p['actual']['excluded'], p['fixed']['excluded']), (1, 2))
        self.assertEqual(delta(29999, 0, 1), 1)
        self.assertIsNone(delta(123, 123, 10001))
        self.assertIsNone(delta(100, 99, 10))

    def test_invalid(self):
        for blob in (self.off[:-1], self.off+b'!', self.off[:-20]+b'!'+self.off[-19:]):
            with self.assertRaises(ValueError):
                inspect(blob, 'off')
        with self.assertRaisesRegex(ValueError, 'режим'):
            inspect(self.listen, 'off')
        # Подмены с верной внешней CRC.
        first = len(unpack(self.off, 'off')[0])
        for tick, field, value, msg in [(0, -1, 1, 'Метки'), (1, 8, 0, 'Этап Wire'),
                                        (0, 3, 30000, 'Диапазон')]:
            data = bytearray(self.off)
            offset = first+tick*PULSE.size
            fields = list(PULSE.unpack_from(data, offset))
            fields[field] = value
            PULSE.pack_into(data, offset, *fields)
            struct.pack_into('<I', data, len(data)-4, zlib.crc32(data[:-4]))
            with self.assertRaisesRegex(ValueError, msg):
                inspect(data, 'off')
        data = bytearray(self.listen)
        TRAILER.pack_into(data, len(data)-TRAILER.size, b'TPE1', 6400, 0, 0)
        struct.pack_into('<I', data, len(data)-4, zlib.crc32(data[:-4]))
        with self.assertRaisesRegex(ValueError, 'События TWAI'):
            inspect(data, 'off')

    def test_blocks(self):
        for mode, data in [('off', self.off), ('listen', self.listen)]:
            uart = Blocks(data, mode)
            for repeat in (False, True):
                buf = io.BytesIO()
                stats = download(uart, buf, repeat=repeat, pcnt=mode)
                self.assertEqual(buf.getvalue(), data)
                self.assertEqual(stats['retries'], [] if repeat else [740])
        with self.assertRaisesRegex(ValueError, 'Заголовок'):
            download(Blocks(self.listen, 'listen'), io.BytesIO(), repeat=True, pcnt='off')
        with self.assertRaisesRegex(ValueError, 'Фаза'):
            download(None, None, pcnt='off', phase='near')

    def test_files(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)/'tp'
            info = capture(folder, io.BytesIO(self.off), {}, synthetic=True, pcnt='off')
            self.assertEqual(info['saved'], 6400)
            meta = json.loads((folder/'session.json').read_text())
            self.assertTrue(meta['synthetic'])
            self.assertEqual((meta['profile'], meta['twai'], meta['motion_enabled']), ('TP1', 'off', False))
            self.assertEqual(b''.join((folder/n).read_bytes() for n in ('run.bin', 'events.bin', 'pulses.bin')),
                             self.off)
            self.assertEqual(json.loads((folder/'pulses.json').read_text())['invalid_imu'], 6)


def summary():
    for scenario in ('quiet', 'off', 'listen', 'gaps'):
        mode = 'listen' if scenario == 'listen' else 'off'
        tl, events, info, _ = inspect(generate(scenario), mode)
        report = validate(tl)
        yield dict(scenario=scenario, synthetic=report['synthetic'], saved=report['saved'],
                   skipped=report['skipped'], events=events['total'], **info)


if __name__ == '__main__':
    if sys.argv[1:] == ['--summary']:
        print(json.dumps(list(summary()), indent=2))
    else:
        unittest.main()
