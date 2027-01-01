"""Имитаторы двух Mini без обращения к USB."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Record
import unittest
from unittest.mock import patch

from compare63 import BOARDS, RIGHT, KEY, experiment
from pair_idle import reference


class Trial(unittest.TestCase):
    def setUp(self):
        def axis(node):
            return Record(config=Record(can_node_id=node, can_heartbeat_rate_ms=100),
                          current_state=1, error=0, motor=Record(error=0),
                          encoder=Record(error=0), controller=Record(error=0))
        self.boards = {s: Record(serial_number=int(s, 16), vbus_voltage=24,
                                 axis0=axis(n), axis1=axis(63)) for s, (n, _) in BOARDS.items()}
        self.right = self.boards[RIGHT].axis1.config
        self.periods = []
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'test'

    def read(self, b):
        cfg = reference(b.axis0.config.can_node_id)
        cfg[KEY] = b.axis1.config.can_heartbeat_rate_ms
        return cfg

    def record(self, folder, period):
        self.periods.append(period)
        for s,b in self.boards.items():
            self.assertEqual(b.axis1.config.can_heartbeat_rate_ms, period if s == RIGHT else 100)
            self.assertEqual(b.axis0.config.can_heartbeat_rate_ms, 100)

    def trial(self, record):
        with patch('compare63.time.sleep'):
            experiment(self.boards, self.read, self.root, record)

    def test_normal(self):
        self.trial(self.record)
        self.assertEqual(self.periods, [100, 0, 0, 100])
        self.assertTrue((self.root/'complete.json').exists())

    def test_restore_on_failure(self):
        def fail(folder, period):
            self.record(folder, period)
            if period == 0:
                raise OSError('USB')
        with self.assertRaises(OSError):
            self.trial(fail)
        self.assertEqual(self.periods, [100, 0])
        self.assertEqual(self.right.can_heartbeat_rate_ms, 100)
        self.assertTrue((self.root/'restored-2.json').exists())

    def test_wrong_state(self):
        self.boards[RIGHT].axis0.current_state = 8
        with self.assertRaises(ValueError):
            self.trial(self.record)
        self.assertEqual(self.periods, [])

    def test_wrong_node(self):
        self.right.can_node_id = 2
        with self.assertRaises(ValueError):
            self.trial(self.record)
        self.assertEqual(self.periods, [])

    def test_fault_before_change(self):
        def fault(folder, period):
            self.record(folder, period)
            self.boards[RIGHT].axis1.error = 1
        with self.assertRaises(ValueError):
            self.trial(fault)
        self.assertEqual(self.periods, [100])
        self.assertEqual(self.right.can_heartbeat_rate_ms, 100)
