import unittest
from loss import Case, run, cases


class StopTests(unittest.TestCase):
    def test_loss_before_first_poll(self):
        result = run(Case(loss_ms=0))
        self.assertEqual(result["reason"], "watchdog")
        self.assertEqual(result["cut_s"], .2)
        self.assertGreater(result["peak_deg"], result["cut_deg"])
        self.assertFalse(result["moving"])

    def test_loss_after_feed(self):
        self.assertAlmostEqual(run(Case(loss_ms=20))["cut_s"], .21325)

    def test_other_sender(self):
        result = run(Case(loss_ms=0, other_feed=True))
        self.assertIsNone(result["cut_s"])
        self.assertTrue(result["moving"])

    def test_loss_after_zero(self):
        self.assertEqual(run(Case(loss_ms=40)), run(Case()))

    def test_static(self):
        self.assertEqual(run(Case(static=.011))["peak_deg"], 0)

    def test_no_excitation(self):
        for gain in (0., .2):
            self.assertEqual(run(Case(hold=True, ki=gain))["peak_deg"], 0)

    def test_bias(self):
        r = run(Case(hold=True, ki=0, initial_integral=.009))
        self.assertEqual(r["reason"], "guard")
        self.assertGreater(r["peak_deg"], 1.08)

    def test_step(self):
        for c in cases():
            if c.hold:
                continue
            with self.subTest(case=c):
                a, b = run(c), run(c, hz=16000)
                self.assertEqual(a["reason"], b["reason"])
                self.assertLess(abs(a["peak_deg"]-b["peak_deg"]), .1)
                self.assertLessEqual(a["max_iq_cmd"], .30)
