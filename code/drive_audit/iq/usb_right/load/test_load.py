import itertools
import unittest
from types import SimpleNamespace
from analyse import *
from capture import run, SERIAL, check


class Tests(unittest.TestCase):
    def test_device(self):
        for serial,node in [('385935803235',2),(SERIAL,1)]:
            axis=SimpleNamespace(config=SimpleNamespace(can_node_id=node))
            with self.assertRaises(RuntimeError):
                run(SimpleNamespace(serial_number=int(serial,16),axis0=axis),None,None)
        for state,errors in [(8,[0]*4),(1,[0,16,0,0])]:
            with self.assertRaises(RuntimeError):
                check(dict(state=state,errors=errors))

    def test_timing(self):
        a=load()
        self.assertEqual(sorted(ORDER),sorted(itertools.permutations(LEVELS)))
        self.assertEqual(list(a['extra'][a['j']==0]),sum(map(list,ORDER),[]))
        for l,r in zip(('t','bt','bend','ct','cend','base_end'),('bt','bend','ct','cend','base_end','end')):
            self.assertTrue(np.all(a[l]<a[r]))
        self.assertTrue(np.all(np.diff(a['t'])>0))
        self.assertTrue(np.all(a['count']<=a['extra']))
        for k in ('iq','id','ref'):
            self.assertEqual(np.ptp(a[k]),0)

    def test_attribution(self):
        a=load()
        for row in summaries(list(windows(a))):
            i=np.flatnonzero((a['extra']==row['extra'])&(a['j']>0))
            self.assertEqual(len(i),960)
            self.assertAlmostEqual(np.mean(a['count'][i-1]),row['avg_extra'])
            v=a['i'+row['phase']][i].reshape(6,N)
            self.assertAlmostEqual(v.mean(),row['mean'])
            self.assertAlmostEqual(v[:,80:].mean(),row['late_mean'])
            dev=abs(v-np.median(v,axis=1,keepdims=True))
            for k in (200,250,300):
                self.assertEqual(np.count_nonzero(dev>k/1000),row['n'+str(k)])
