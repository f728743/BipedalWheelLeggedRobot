"""Имитаторы двух осей, без USB."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as Record
import unittest
from unittest.mock import patch

from pair_idle import BOARDS, reference, release


class Axis:
    def __init__(self, node, writes):
        self.config = Record(can_node_id=node)
        self.motor = Record(error=0)
        self.encoder = Record(error=0, pos_estimate=0, vel_estimate=0)
        self.controller = Record(error=0, input_vel=0, input_torque=0)
        self.current_state = 8
        self.error = 0
        self.writes = writes
        self.stuck = False

    @property
    def requested_state(self):
        raise AssertionError

    @requested_state.setter
    def requested_state(self, value):
        self.writes.append((self.config.can_node_id, value))
        if not self.stuck:
            self.current_state = value


class TestPair(unittest.TestCase):
    def setUp(self):
        self.writes = []
        self.devices = {s: Record(serial_number=int(s, 16), axis0=Axis(n, self.writes),
                                  vbus_voltage=24., cfg=reference(n)) for s, (n, _) in BOARDS.items()}
        self.left, self.right = self.devices.values()

    def attempt(self):
        with tempfile.TemporaryDirectory() as d, patch('pair_idle.time.sleep'), redirect_stdout(io.StringIO()):
            release(self.devices, lambda b: dict(b.cfg), Path(d)/'run')

    def test_idle_only(self):
        self.left.cfg['axis0.encoder.config.offset'] += 1
        self.attempt()
        self.assertEqual(self.writes, [(1, 1), (2, 1)])

    def test_failures(self):
        for fault in ('serial', 'node', 'axis', 'config', 'command', 'state'):
            with self.subTest(fault=fault):
                self.setUp()
                if fault == 'serial':
                    self.right.serial_number = self.left.serial_number
                if fault == 'node':
                    self.right.axis0.config.can_node_id = 1
                if fault == 'axis':
                    self.right.axis0.encoder.error = 4
                if fault == 'config':
                    self.right.cfg['axis0.motor.config.current_lim'] = 1
                if fault == 'command':
                    self.left.axis0.controller.input_vel = 3
                if fault == 'state':
                    self.left.axis0.current_state = 7
                with self.assertRaises(ValueError):
                    self.attempt()
                self.assertEqual(self.writes, [])

    def test_no_retry(self):
        self.left.axis0.stuck = True
        with self.assertRaises(ValueError):
            self.attempt()
        self.assertEqual(self.writes, [(1, 1)])

    def test_left_fault_before_release(self):
        def backup(board):
            if board is self.right:
                self.left.axis0.current_state = 1
                self.left.axis0.error = 0x20
                self.left.axis0.motor.error = 0x10
            return dict(board.cfg)

        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            folder = Path(d)/'run'
            with self.assertRaisesRegex(ValueError, 'ID 1:'):
                release(self.devices, backup, folder)
            self.assertEqual(self.writes, [])
            left = json.loads((folder/'ready-1.json').read_text())
            right = json.loads((folder/'ready-2.json').read_text())
            self.assertEqual((left['state'], left['errors']), (1, [32, 16, 0, 0]))
            self.assertEqual((right['state'], right['errors']), (8, [0, 0, 0, 0]))
