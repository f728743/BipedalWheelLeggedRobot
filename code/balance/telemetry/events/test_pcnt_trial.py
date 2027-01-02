"""Проверка журналов стенда TP1 без USB."""
from pathlib import Path
import unittest

from pcnt_trial import BOARDS, ORDER, load, measure
from pcnt_density import window
from pair_idle import check_config

ROOT = Path(__file__).parent/'pcnt-20270101-204937'
IDLE = ROOT.parents[3]/'drive_audit/iq/pair-20270101-204908'


class PcntTrial(unittest.TestCase):
    def test_routing_reference(self):
        baseline = window(ROOT/'2-off', 'off', routing=True)
        self.assertEqual(baseline['dense_fixed'], dict(active=1033, failed_active=19,
                         excluded=11, failed_excluded=0, quiet=0, failed_quiet=0))
        self.assertEqual((baseline['dense_runs'], baseline['runs_with_failures']), (55, 15))
        quiet = window(ROOT/'3-off', 'off', routing=True)
        self.assertEqual((quiet['fixed']['active'], quiet['dense_runs']), (0, 0))
        with self.assertRaisesRegex(ValueError, 'Несопоставимые условия'):
            window(ROOT/'1-listen', 'listen', routing=True)

    def test_idle(self):
        for serial, (node, _) in BOARDS.items():
            cfg = load(ROOT/f'backup-{node}.json')
            check_config(cfg, node)
            for stage in ('before', 'after'):
                self.assertEqual(cfg, load(IDLE/f'{stage}-{node}.json'))
            for stage, states in [('initial', (8, 8)), ('ready', (8, 8)), ('released1', (1, 8)),
                                  ('released2', (1, 1)), ('confirmed', (1, 1)), ('final', (1, 1))]:
                state = load(IDLE/f'{stage}-{node}.json')
                self.assertEqual((state['serial'], state['node'], state['state'], state['errors']),
                                 (serial, node, states[node-1], [0]*4))
            for stage in ('initial', 'after1', 'after2', 'after3', 'after4'):
                state = load(ROOT/f'{stage}-{node}.json')
                self.assertEqual(state['serial'], serial)
                self.assertEqual(state['axes'], [dict(node=n, state=1, errors=[0]*4, period=100)
                                                 for n in (node, 63)])

    def test_records(self):
        summary = load(ROOT/'summary.json')
        density = load(ROOT/'density.json')
        self.assertEqual((len(summary), len(density)), (4, 4))
        for i, mode in enumerate(ORDER, 1):
            folder = ROOT/f'{i}-{mode}'
            meta = load(folder/'session.json')
            self.assertEqual([meta[k] for k in ('commit', 'period_us', 'i2c_hz', 'pcnt_gpio', 'filter_ns')],
                             ['98b581f', 5000, 400000, 4, 500])
            result = measure(folder, mode)
            self.assertEqual(result, summary[i-1])
            self.assertEqual(result['late'], 0)
            details = window(folder, mode)
            for key in ('runs', 'long_start_gap_ticks', 'per_count'):
                details[key] = {str(k):v for k,v in details[key].items()}
            self.assertEqual(details, density[i-1])
            bins = details['by_run'].values()
            self.assertEqual(sum(b['ticks'] for b in bins), 6399)
            self.assertEqual(sum(b['failed'] for b in bins)+details['last_tick_failed'], result['invalid_imu'])
            self.assertEqual(sum(b['edges'] for b in bins), result['edges'])


class PcntGuards(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from tempfile import TemporaryDirectory
        from pair_idle import reference

        def axis(node):
            return SimpleNamespace(config=SimpleNamespace(can_node_id=node, can_heartbeat_rate_ms=100),
                                   current_state=1, motor=SimpleNamespace(error=0),
                                   encoder=SimpleNamespace(error=0), controller=SimpleNamespace(error=0),
                                   error=0)

        self.boards = {s: SimpleNamespace(serial_number=int(s, 16), vbus_voltage=24,
                                          axis0=axis(n), axis1=axis(63)) for s,(n,_) in BOARDS.items()}
        self.left = self.boards[next(iter(BOARDS))]
        self.cfg = lambda b: reference(b.axis0.config.can_node_id)
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'tp1'

    def trial(self, record, **kwargs):
        from unittest.mock import patch
        from pcnt_trial import run
        with patch('pcnt_trial.record', side_effect=record), patch('pcnt_trial.measure', return_value={}):
            run(self.root, self.boards, self.cfg, 'test', **kwargs)

    def test_routing(self):
        from pcnt_trial import order_for
        calls = []
        self.trial(lambda folder, mode, commit: calls.append((folder.name, mode)), routing='B')
        self.assertEqual(calls, [(f'{i}-off', 'off') for i in range(1, 4)])
        self.assertEqual(load(self.root/'routing.json')['layout'], 'B')
        self.assertEqual(order_for(self.root), ('off',)*3)
        self.assertEqual(order_for(ROOT), ORDER)
        for i in range(1, 4):
            for node in (1, 2):
                self.assertTrue((self.root/f'after{i}-{node}.json').exists())

    def test_not_idle(self):
        self.left.axis0.current_state = 8
        with self.assertRaisesRegex(ValueError, 'состояние'):
            self.trial(lambda *_: self.fail('Запуск до IDLE'))

    def test_stop_after_error(self):
        calls = []

        def error(folder, mode, commit):
            calls.append(mode)
            self.left.axis0.error = 1

        with self.assertRaisesRegex(ValueError, 'состояние'):
            self.trial(error)
        self.assertEqual(calls, ['listen'])
        self.assertEqual(load(self.root/'after1-1.json')['axes'][0]['errors'][0], 1)

    def test_after_disconnect(self):
        def error(*args):
            raise OSError('UART')

        with self.assertRaises(OSError):
            self.trial(error)
        for node in (1, 2):
            self.assertTrue((self.root/f'after1-{node}.json').exists())
        self.assertFalse((self.root/'after2-1.json').exists())
