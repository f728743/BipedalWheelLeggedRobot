import sys
import unittest
import numpy as np
from fit import BASE, HZ, fit, inputs, replay, step
from sine_check import compare

sys.path.insert(0, '..')
from model import simulate


class FitTests(unittest.TestCase):
    def test_base_matches_original(self):
        for a in inputs().values():
            ticks = np.rint((a['t']-a['t'][0])*HZ).astype(int)
            self.assertTrue(np.all(np.diff(ticks)>0))
            refs = np.repeat(a['ref'][:-1], np.diff(ticks))
            expected = np.array([0.] + [r[3] for r in simulate(refs, .2)])
            np.testing.assert_allclose(replay(a, BASE)[0][:,0], expected[ticks], atol=1e-12)

    def test_ranking(self):
        groups = fit(inputs()['Slow'])
        for name, group in zip(('constant','ramp','bounded'), groups):
            stored = np.loadtxt(name+'.csv', delimiter=',', skiprows=1)
            np.testing.assert_allclose(group[:30], stored, rtol=1e-8)
        self.assertTrue(np.all(groups[2][:,1]+groups[2][:,3] < 12))

    def test_stiction_and_sign(self):
        params = np.array([[.0001,6,2.5,8,-.144]]*3).T
        zero = np.zeros(3)
        _, v, _ = step(zero, zero, zero, np.array([.5,-.5,.5]),
                       np.array([-.16,-.16,-.138]), params)
        self.assertGreater(v[0],0)
        self.assertEqual(v[0],-v[1])
        self.assertEqual(v[2],0)

    def test_sine(self):
        rows = list(compare(2))
        self.assertEqual(len(rows),36)
        self.assertTrue(any(r[4] > .7 for r in rows if r[1]=='base'))
        self.assertTrue(all(r[4] == 0 and r[5] == '' for r in rows if r[1]=='ramp'))
