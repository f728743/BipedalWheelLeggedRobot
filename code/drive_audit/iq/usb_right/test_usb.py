import unittest
from types import SimpleNamespace
import collect
from report import *


class UsbTests(unittest.TestCase):
    def test_idle_only(self):
        for state,errors in [(8,[0]*4),(1,[0,16,0,0])]:
            with self.assertRaises(RuntimeError):
                collect.check(dict(state=state,errors=errors))
        collect.check(dict(state=1,errors=[0]*4))
        for serial,node in [('385935803235',2),(collect.SERIAL,1)]:
            axis=SimpleNamespace(config=SimpleNamespace(can_node_id=node))
            with self.assertRaises(RuntimeError):
                collect.run(SimpleNamespace(serial_number=int(serial,16),axis0=axis),None,None)

    def test_order(self):
        a=read()
        self.assertTrue(np.all(np.diff(a['t'])>0))
        self.assertEqual(list(a['ms'][a['j']==0]),[m for seq in ORDER for m in seq])
        self.assertEqual(len(set(ORDER)),6)
        for k in ('iq','id','ref'):
            self.assertEqual(np.ptp(a[k]),0)

    def test_counts(self):
        a=read()
        for r in summary(list(windows(a))):
            selected=(a['ms']==r['ms'])&(a['j']!=0)
            x=a['i'+r['phase']][selected].reshape(6,200)
            self.assertEqual(r['n'],1200)
            self.assertAlmostEqual(r['mean'],x.mean())
            y=np.abs(x-np.median(x,axis=1,keepdims=True))
            for k in (200,250,300):
                self.assertEqual(r['n'+str(k)],np.count_nonzero(y>k/1000))
