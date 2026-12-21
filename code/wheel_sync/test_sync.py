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
