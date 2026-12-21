import unittest
from model import HZ, stop
from policies import compare


class TestPolicies(unittest.TestCase):
    def test_baseline(self):
        for rpm in (1,2):
            for case,mode in [('steady','PI'),('loaded','loaded')]:
                self.assertAlmostEqual(compare(rpm,'PI',case=case)['after_zero_mm'],
                                       stop(rpm,.2,mode)['net_mm'])

    def test_reset_once(self):
        for case in ('steady','loaded'):
            self.assertAlmostEqual(compare(1,'reset',case=case)['after_zero_mm'],
                                   stop(1,.2,'zero')['net_mm'])

    def test_braking_only(self):
        for p in ('reset','fade50'):
            self.assertEqual(compare(1,p)['start_ms'],compare(1,'PI')['start_ms'])

    def test_cap(self):
        self.assertIsNone(compare(1,'cap4')['start_ms'])

    def test_resolution(self):
        for p in ('PI','cap6','reset','fade50'):
            for case in ('ramp','steady','loaded'):
                def error(h):
                    return compare(2,p,case=case,hz=h)['brake_error_mm']
                self.assertLess(abs(error(HZ)-error(HZ*2)),.005)

    def test_fade_timing(self):
        for rpm in (1,2):
            for case in ('steady','loaded'):
                a,b = [compare(rpm,p,case=case) for p in ('fade50','late50')]
                self.assertEqual(a['after_zero_mm'],b['after_zero_mm'])
            self.assertEqual(compare(rpm,'late50')['start_ms'],compare(rpm,'PI')['start_ms'])
