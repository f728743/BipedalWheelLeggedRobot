import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from policies import compare

class SweepTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=np.genfromtxt('raw.csv',delimiter=',',names=True,dtype=None)

    def test_grid(self):
        d=self.data
        self.assertEqual(len(d),124488)
        self.assertTrue(np.all(np.isfinite(d['wheel_mm'])))
        self.assertEqual(set(d['tau']),{-1,0,*range(5,201,5)})

    def test_play(self):
        d=self.data
        locked=d['mode']<2
        np.testing.assert_equal(d['wheel_mm'][locked],d['rotor_mm'][locked])
        self.assertGreater(max(abs(d['wheel_mm']-d['rotor_mm'])),.1)
        self.assertTrue(np.all(abs(d['offset_mm']+2*d['reverse_mm']-d['wheel_mm'])<1e-6))

    def test_old_model(self):
        d=self.data
        for r in d[(d['mode']==0)&(d['plant']==0)&np.isin(d['tau'],[-1,0,50])]:
            policy={-1:'PI',0:'reset',50:'late50'}[r['tau']]
            old=compare(r['rpm'],policy,case=['ramp','steady','loaded'][r['case']])
            self.assertAlmostEqual(r['wheel_mm'],old['after_zero_mm'],places=6)

    def test_reset(self):
        d=self.data
        r=d[d['tau']==0]
        np.testing.assert_equal(r['wheel_mm'][r['case']==1],r['wheel_mm'][r['case']==2])
