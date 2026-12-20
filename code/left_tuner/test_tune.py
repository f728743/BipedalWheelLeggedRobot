import unittest
from unittest.mock import patch
from types import SimpleNamespace as N
import tune

class TestTuner(unittest.TestCase):
    def test_search(self):
        calls = []
        def trial(k):
            calls.append(k)
            return (k == .035, .05-k, .7, .4)
        result = tune.search(trial)
        self.assertEqual(len(calls), 11)
        self.assertEqual(calls[-4:], [.035,.035,.04,.04])
        self.assertEqual(tune.rank(result)[0], .035)

    def test_stop(self):
        c = N(input_pos=.4, config=N(vel_gain=.02,pos_gain=30,vel_integrator_gain=.2),vel_integrator_torque=0)
        rows = []
        def read(b):
            return [c.input_pos,c.input_pos,2 if len(rows)>55 else 0,0,24,8,0,0,0,0]
        with patch.object(tune,'check'),patch.object(tune,'read',read),patch.object(tune.time,'sleep'):
            with self.assertRaises(RuntimeError):
                tune.run(N(axis0=N(controller=c)),N(writerow=rows.append),[.035,.04],.4)
        self.assertEqual(c.config.vel_gain,.02)
        self.assertEqual(len(rows),57)
        self.assertTrue(all(r[1]==.035 for r in rows))

    def test_replay(self):
        a = [tune.score(f)[1][0] for f in (tune.ROOT/'logs').glob('Gain-40*.csv')]
        self.assertEqual((len(a),sum(a)),(3,2))

if __name__ == '__main__':
    unittest.main()
