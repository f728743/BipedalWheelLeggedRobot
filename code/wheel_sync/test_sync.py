import unittest
import tempfile
import wave
from pathlib import Path
from array import array
from sync import make_wave


class Test(unittest.TestCase):
    def test_audio(self):
        with tempfile.TemporaryDirectory() as d:
            audio = Path(d)/'cue.wav'
            make_wave(audio)
            with wave.open(str(audio)) as f:
                self.assertEqual(f.getframerate(), 48000)
                self.assertEqual(f.getnframes(), 292800)
                x = array('h', f.readframes(f.getnframes()))
            self.assertFalse(any(x[4800:288000]))
            for samples, cycles in [(x[:4800],120), (x[288000:],240)]:
                self.assertEqual(sum(a <= 0 < b for a,b in zip(samples,samples[1:])),cycles)

    def test_clock(self):
        from sync import cue_offset, uptime_ns
        import subprocess
        before = uptime_ns()
        stamp = int(subprocess.check_output(
            ['swift', str(Path(__file__).with_name('cue.swift')), '--clock-only']))
        self.assertLessEqual(before, stamp)
        self.assertLessEqual(stamp, uptime_ns())
        self.assertAlmostEqual(cue_offset(stamp+10**9, stamp+10**6), .999)
        for start in [0, stamp+10**9]:
            with self.assertRaises(ValueError):
                cue_offset(stamp+10**9, start)
