import unittest
import numpy as np
from analyse import measure, stats, trials, velocity


class ResponseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = list(trials())
        cls.rows = [measure(t) for t in cls.data]

    def test_archive(self):
        self.assertEqual(len(self.rows),11)
        peaks = [r['peak_deg'] for r in self.rows[:9]]
        np.testing.assert_allclose(peaks,[.151,.159,.266,.394,.466,.794,.835,.903,1.284],atol=.0005)
        self.assertTrue(all(r['n_on']==4 and r['n_off']==8 for r in self.rows[:8]))
        self.assertTrue(np.isnan(self.rows[8]['return_deg']))
        self.assertTrue(np.isnan(self.rows[-1]['return_deg']))

    def test_zero_choice(self):
        for trial in self.data[:8]:
            r = measure(trial)
            self.assertAlmostEqual(r['return_deg'],measure(trial,n=6)['return_deg'])
            self.assertAlmostEqual(r['return_deg']+r['off_deg'],r['on_deg'])

    def test_linear_fit(self):
        row = [dict(torque_mNm=x,on_deg=x*.1,return_deg=x*.07) for x in range(2,10)]
        for metric,c in [('on_deg',.1),('return_deg',.07)]:
            np.testing.assert_allclose(stats(row)[metric],[c,0,0,c,c],atol=1e-14)

    def test_velocity_against_numerical_pi(self):
        _,_,pulse,after = self.data[-1]
        compliance = stats(self.rows[:8])['on_deg'][0]
        exact = velocity(pulse,after,compliance)
        x = integral = 0.
        k = .36/compliance
        trace = np.r_[pulse,after]
        for ref,dt,expected in zip(trace['input_vel'],np.diff(trace['t']),exact[1:]):
            for _ in range(500):
                v = ref+(integral-k*x)/.02
                integral += .2*(ref-v)*dt/500
                x += v*dt/500
                self.assertLess(abs(k*x),.012)
            self.assertAlmostEqual(x*360,expected,delta=.00015)
