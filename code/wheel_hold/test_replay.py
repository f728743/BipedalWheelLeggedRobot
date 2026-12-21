import json
import unittest
from pathlib import Path
from replay import replay


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.log = json.loads(Path(__file__).with_name("Integral.json").read_text())

    def test_recording(self):
        model, constant = replay(self.log)
        self.assertAlmostEqual(model, .000118329, places=8)
        self.assertLess(model, constant/50)

    def test_zero_gain(self):
        self.log["gains"][2] = 0.
        model, constant = replay(self.log)
        self.assertEqual(model, constant)

    def test_invalid(self):
        for key, value in (("t", .1), ("goal", 1.), ("state", 1), ("errors", [1,0,0,0])):
            with self.subTest(key=key):
                row = self.log["samples"][1]
                old = row[key]
                row[key] = value
                with self.assertRaises(ValueError):
                    replay(self.log)
                row[key] = old
