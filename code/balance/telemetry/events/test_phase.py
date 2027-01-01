"""Повторный анализ стендовой серии без USB, включая полные heartbeat до первого среза."""
from pathlib import Path
import unittest

from phase import ORDER, series
from verify63 import BOARDS, check_config, load
from analyze import FRAME, END, analyze
from can_events import split, nearest_gap

ROOT = Path(__file__).parent/'phase-20270101-201828'
IDLE = ROOT.parents[3]/'drive_audit/iq/pair-20270101-201821'


class PhaseTrial(unittest.TestCase):
    def test_idle(self):
        for serial, (node, _) in BOARDS.items():
            cfg = load(ROOT/f'backup-{node}.json')
            check_config(cfg, node)
            for stage in ('before', 'after'):
                self.assertEqual(cfg, load(IDLE/f'{stage}-{node}.json'))
            for stage in ('initial', 'after1', 'after2', 'after3', 'after4'):
                state = load(ROOT/f'{stage}-{node}.json')
                self.assertEqual(state['serial'], serial)
                self.assertEqual(state['axes'], [dict(node=n, state=1, errors=[0]*4, period=100)
                                                 for n in (node, 63)])

    def test_records(self):
        results = series(ROOT)
        self.assertEqual(results, load(ROOT/'summary.json'))
        self.assertEqual([r['planned']['close'] for r in results], [309, 0, 1560, 320])
        self.assertEqual([r['planned']['failed_close'] for r in results], [3, 0, 35, 7])
        self.assertEqual([r['actual']['failed_other'] for r in results], [0, 0, 0, 1])
        for i, phase in enumerate(ORDER, 1):
            folder = ROOT/f'{i}-{phase}'
            tl, events, lost = split((folder/'run.bin').read_bytes()+(folder/'events.bin').read_bytes())
            info = analyze(tl)
            self.assertFalse(lost or info['synthetic'] or info['late'] or info['skipped'])
            self.assertEqual(info['invalid_imu'], results[i-1]['planned']['failed_close'])
            self.assertEqual(info['can_counts'], dict(malformed=0, missed=0, overrun=0,
                                                     bus_errors=78 if i == 3 else 0))
            for _, ident, _, size, flags, payload in events:
                self.assertIn(ident, (33, 65, 2017))
                self.assertEqual((size, flags, payload), (8, 0, bytes.fromhex('0000000001000000')))
            wheels = [t for t, ident, *_ in events if ident in (33, 65)]
            virtual = [t for t, ident, *_ in events if ident == 2017]
            self.assertEqual(len(wheels), 642)
            self.assertEqual(len(virtual), 28624 if i == 3 else 642)
            if i == 3:
                rows = list(FRAME.iter_unpack(tl[:-END.size]))
                bad = [r for r in rows if not r[73] & 1]
                self.assertEqual(min(nearest_gap(wheels, r[3], r[4]) for r in bad), 1947)
                self.assertEqual(max(nearest_gap(virtual, r[3], r[4]) for r in bad), 57)
                self.assertTrue(all(r[63] == rows[r[1]-1][63] for r in bad))
