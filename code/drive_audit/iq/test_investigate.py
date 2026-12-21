from types import SimpleNamespace
import unittest
from diagnostics import capture
from investigate import *


class Tests(unittest.TestCase):
    def test_log_selection(self):
        rows,events = logs()
        self.assertEqual(sum(r['n'] for r in rows),6153)
        high = [r for r in events if abs(r['iq_A'])>.6]
        self.assertEqual([r['series'] for r in high],['swing1','Ki20-pm'])
        self.assertEqual(high[-1]['next_A'],'')
        self.assertAlmostEqual(high[-1]['iq_A'],.757492959)
        for r in rows:
            if r['series'].startswith('Ki'):
                self.assertLessEqual(r['peak_abs_ref'],MAX_REF)

    def test_saturated_sequence(self):
        for delay in (0,1,1.5,2,3):
            h = response(np.r_[1.,np.zeros(799)],delay)
            self.assertTrue(np.all(h[:int(delay)]==0))
            self.assertAlmostEqual(sum(h),1)
            ref = MAX_REF*np.sign(h[::-1])
            self.assertAlmostEqual(response(ref,delay)[-1],sum(abs(h))*MAX_REF)
            np.testing.assert_allclose(response(np.ones(800),delay),h.cumsum(),atol=1e-12)

    def test_bound(self):
        rows = list(bounds())
        self.assertEqual(len(rows),25)
        self.assertTrue(all(r['step_peak_A']<=r['max_100ms_A']+1e-12 for r in rows))
        self.assertAlmostEqual(max(r['combined_A'] for r in rows),.489223421)
        self.assertAlmostEqual(adc(.0005)['phase_lsb_A'],.0201416015625)

    def test_optional_readings(self):
        ic = SimpleNamespace(I_measured_report_filter_k=0, Iq_setpoint=.12)
        m = SimpleNamespace(current_control=ic,phase_current_rev_gain=.0125)
        a = SimpleNamespace(motor=m,current_state=1)
        r = capture(a)['readings']
        self.assertIsNone(r['motor.DC_calib_phB']['value'])
        self.assertEqual(r['current_control.I_measured_report_filter_k']['value'],0)
        self.assertTrue(all(v['end']>=v['t'] for v in r.values()))
