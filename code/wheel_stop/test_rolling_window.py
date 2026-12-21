from unittest import TestCase
from rolling_window import motion

class MotionTests(TestCase):
    def test_motion_both_directions(self):
        for speed in [4,-4]:
            steps, ok = motion([(i*.01, speed*i*.01) for i in range(14)],.125,.03)
            self.assertTrue(ok)
            for x in steps:
                self.assertAlmostEqual(x,speed*.04)

    def test_reject_rest_and_jerk(self):
        for trajectory in [lambda t:t*.01, lambda t:min(t,.06)*4,
                           lambda t:abs(t-.07)*4,lambda t:t**3*1000]:
            self.assertFalse(motion([(i*.01,trajectory(i*.01)) for i in range(14)],.125,.03)[1])

    def test_missing_data(self):
        with self.assertRaises(ValueError):
            motion([(i*.01,i*.01) for i in range(14) if i not in (6,7)],.125,.001)
