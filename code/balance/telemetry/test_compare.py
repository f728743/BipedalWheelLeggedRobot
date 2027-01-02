"""TI1 на Mac без последовательного порта."""
from pathlib import Path
import struct
import subprocess
import unittest
import zlib

from types import SimpleNamespace
from imu_compare import HEADER, ROW, SIZE, download, esp_port, inspect

GEN = Path(__file__).resolve().parents[1]/'cpp/build/synthetic-compare'


class Uart:
    def __init__(self, data, offline=False, powered=False):
        self.offline = offline
        self.profile = b'TI1A' if powered else b'TI1F'
        self.data = data
        self.damage = True

    def reset_input_buffer(self):
        self.reply = b''

    def write(self, command):
        if command == b'?':
            self.reply = b'PASSIVE '+self.profile+b'\n' if self.offline else b'PASSIVE TI1\n'
        elif command == b'S' and self.offline:
            self.reply = b'READY '+self.profile+b' S\nTI1 S BLOCK\n'
        elif command in (b'S', b'D'):
            self.reply = (b'SPI WHO=47,47,47\nREADY TI1 S\n' if command == b'S' else b'') + b'TI1 S BLOCK\n'
        else:
            assert command[:1] == b'G'
            offset = int.from_bytes(command[1:], 'little')*4096
            block = self.data[offset:offset+4096]
            self.reply = command[1:]+block+struct.pack('<I', zlib.crc32(block)^self.damage)
            self.damage = False

    def readline(self):
        line, _, self.reply = self.reply.partition(b'\n')
        return line

    def read(self, n):
        assert len(self.reply) == n
        return self.reply


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {m: subprocess.check_output([GEN, m]) for m in 'IS'}

    def test_sensor(self):
        for mode, data in self.data.items():
            r = inspect(data, mode, True)
            self.assertEqual(len(data), SIZE)
            self.assertEqual(r['edges'], 3199*378)
            self.assertEqual(r['excluded_periods'], 0)
            g = r['groups']
            self.assertEqual(g['all']['failed'], 4 if mode == 'I' else 2)
            self.assertEqual(g['all']['changed'], 2)
            self.assertEqual(g['all']['large'], 1)
            self.assertEqual(g['dense_initial_active']['shifts'], 1)
            self.assertEqual(g['fixed_excluded']['ticks'], 2 if mode == 'I' else 1)
            self.assertEqual(r['events'][0]['shift_indices'], [1])
            if mode == 'I':
                self.assertEqual([e['wire']['attempt'] for e in r['events'] if e['wire']], [0, 2])

    def test_integrity(self):
        data = self.data['S']
        for d in (data[:-1], data+b'x', data[:-1]+bytes([data[-1]^1])):
            self.assertRaises(ValueError, inspect, d, 'S', True)
        self.assertRaises(ValueError, inspect, data, 'I', True)
        self.assertRaises(ValueError, inspect, data, 'S')
        start = HEADER.size
        for offset in (0, 2):
            row = data[start+offset*ROW.size:start+(offset+1)*ROW.size]
            d = data[:start+ROW.size]+row+data[start+2*ROW.size:-4]
            self.assertRaises(ValueError, inspect, d+struct.pack('<I', zlib.crc32(d)), 'S', True)

    def test_offline(self):
        uart = Uart(self.data['S'], True)
        self.assertRaises(ValueError, download, uart, 'S')
        self.assertRaises(ValueError, download, Uart(self.data['S']), 'S', offline=True)
        self.assertEqual(download(uart, 'S', offline=True), (self.data['S'], [0]))
        self.assertEqual(download(uart, 'S', True), (self.data['S'], []))

    def test_idle(self):
        uart = Uart(self.data['S'], True, True)
        self.assertRaises(ValueError, download, uart, 'S', offline=True)
        self.assertRaises(ValueError, download, Uart(self.data['S'], True), 'S', offline=True, powered=True)
        self.assertEqual(download(uart, 'S', offline=True, powered=True), (self.data['S'], [0]))

    def test_ports(self):
        upper = SimpleNamespace(device='/dev/cu.test1', vid=0x303a, pid=0x1001,
                                serial_number='AC:A7:04:F2:72:40')
        lower = SimpleNamespace(device='/dev/cu.test2', vid=0x1a86, pid=0x55d3,
                                serial_number='5C36140830')
        self.assertIs(esp_port([upper, lower], True), upper)
        self.assertIs(esp_port([upper, lower], False), lower)
        self.assertRaises(ValueError, esp_port, [lower], True)
        upper.serial_number = 'other'
        self.assertRaises(ValueError, esp_port, [upper], True)

    def test_transfer(self):
        uart = Uart(self.data['S'])
        self.assertEqual(download(uart, 'S'), (self.data['S'], [0]))
        self.assertEqual(download(uart, 'S', True), (self.data['S'], []))


if __name__ == '__main__':
    unittest.main()
