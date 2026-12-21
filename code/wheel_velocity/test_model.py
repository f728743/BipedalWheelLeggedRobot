import unittest
from model import BASE, CAP, HZ, MM, RPM, pi, profile, run, stop, tick


class TestModel(unittest.TestCase):
    def test_static(self):
        for rpm in (1,2):
            self.assertIsNone(run(rpm,0,BASE,profile(rpm,HZ))['start_s'])

    def test_saturated(self):
        self.assertEqual(tick(0,CAP,1,.2,BASE,1/HZ)[1],CAP*.99)

    def test_coast(self):
        distance = MM*pi*BASE[0]*(2/RPM)**2/BASE[2]
        self.assertAlmostEqual(stop(2,0,'IDLE')['net_mm'],distance,places=5)

    def test_refine(self):
        for rpm in (1,2):
            a,b = [run(rpm,.2,BASE,profile(rpm,h),h) for h in (HZ,2*HZ)]
            self.assertLess(abs(a['start_s']-b['start_s']),.0003)
            self.assertLess(abs(a['peak_rpm']-b['peak_rpm']),.005)
            self.assertLess(abs(stop(rpm,.2,'PI')['net_mm']-
                                stop(rpm,.2,'PI',hz=2*HZ)['net_mm']),.002)
