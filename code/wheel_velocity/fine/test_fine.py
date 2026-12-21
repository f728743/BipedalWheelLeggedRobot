import unittest
from report import read, np


class FineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=read()

    def test_tau(self):
        self.assertTrue(np.all(self.d[...,5]==[-1,*range(5,21)]))
        self.assertTrue(np.isfinite(self.d).all())

    def test_no_pause(self):
        for case in (4,6):
            a=self.d[:,:,:,:,case,:,6:]
            self.assertTrue(np.all(a==a[...,:1,:]))

    def test_counts(self):
        self.assertTrue(np.all(self.d[...,14]<=self.d[...,15]))
        self.assertTrue(np.all(self.d[...,15]==np.array([0,0,0,0,7,7,19,19])[:,None]))
        self.assertTrue(np.all((self.d[...,10]>0)==(self.d[...,12]>0)))

    def test_previous_sweep(self):
        old=np.genfromtxt('../sweep/summary.csv',delimiter=',',names=True,dtype=None)
        for r in old:
            if r['mode']<3 or r['tau'] not in (-1,5,10,15,20):
                continue
            i=0 if r['tau']==-1 else r['tau']-4
            block=self.d[r['mode']-3,:,:,:,r['case'],i,6]
            self.assertAlmostEqual(np.percentile(block,95),r['p95'],places=6)
