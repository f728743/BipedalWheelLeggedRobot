import unittest
from audit import *


class AuditTests(unittest.TestCase):
    def test_snapshot(self):
        folder = Path('20261221-194911')
        b = json.loads((folder/'backup.json').read_text())
        board = json.loads((folder/'board.json').read_text())
        self.assertEqual(len(b),307)
        self.assertEqual(b.keys(),SNAP.keys())
        self.assertEqual({k for k in b if b[k]!=SNAP[k]},
                         {'axis0.encoder.config.offset','axis0.encoder.config.offset_float'})
        np.testing.assert_allclose([board['kp'],board['ki']],[L*1000,R*1000],rtol=1e-6)

    def test_logs(self):
        rows = list(map(json.loads,Path('20261221-194911/samples.jsonl').read_text().splitlines()))
        self.assertTrue(all(r['state']==8 and not any(r['errors']) for r in rows))
        x = np.array([r['pos']-r['goal'] for r in rows])
        indices = np.flatnonzero(np.diff(np.signbit(x)))+1
        self.assertEqual(len(indices),10)
        self.assertTrue(all(x[j]*rows[j]['integral']>0 for j in indices))

    def test_limits(self):
        self.assertEqual([r['steps'] for r in clipped()],[7,8])
        for r in clipped():
            self.assertAlmostEqual(r['reference_A'],r['reconstructed_A'],places=7)
        for r in holds():
            self.assertLess(r['grid_error'],1e-5)
        self.assertAlmostEqual(current(1000)[-1],.1,places=6)

    def test_no_position_loop_in_velocity_mode(self):
        with open('sweep.csv') as f:
            a = list(csv.DictReader(f))
        self.assertEqual(len(a),60)
        for freq in ('1','2'):
            for noise in ('0','2'):
                b = {r['case']:r for r in a if r['hz']==freq and r['noise']==noise}
                self.assertEqual(dict(b['base'],case='X20'), b['X20'])
