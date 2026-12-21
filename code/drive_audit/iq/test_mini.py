import csv
from types import SimpleNamespace
import unittest
from idle_read import run, BOARDS
from compare_mini import D, sides, load, np


class ComparisonTests(unittest.TestCase):
    def test_device_guard(self):
        for serial,(node,_) in BOARDS.items():
            axis=SimpleNamespace(config=SimpleNamespace(can_node_id=3-node))
            board=SimpleNamespace(serial_number=int(serial,16),axis0=axis)
            with self.assertRaisesRegex(RuntimeError,'Unexpected device'):
                run(board,None,None,serial)
            self.assertFalse(hasattr(axis,'requested_state'))

    def test_statistics(self):
        with (D/'mini_windows.csv').open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),8)
        for side,_,_,folder,repeat in sides:
            for n,path in enumerate((folder/'samples.jsonl',repeat),1):
                a=load(path)
                for p in 'bc':
                    row,=[r for r in rows if (r['side'],int(r['window']),r['phase'])==(side,n,p)]
                    v=a['i'+p]
                    self.assertEqual(int(row['n']),len(v))
                    for threshold in (200,250,300):
                        self.assertEqual(int(row['n'+str(threshold)]),
                            np.count_nonzero(abs(v-np.median(v))>threshold/1000))
