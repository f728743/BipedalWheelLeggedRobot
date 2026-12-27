"""Проверка анализа покоя и канала температуры без ESP32."""
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

import numpy as np
from cycle_read import TEMP, read_temperature
from rest_stats import HZ, spectrum, temperature


def packet(code):
    data = TEMP.pack(*([code]*502), 0)[:-4]
    return data + zlib.crc32(data).to_bytes(4, 'little')


def main():
    t = np.arange(8*HZ)/HZ
    # Амплитуда 2 °/с на 11 Гц, постоянное смещение и составляющая вне полосы.
    signal = 4 + 2*np.sin(2*np.pi*11*t) + np.cos(2*np.pi*30*t)
    f, p = spectrum(signal)
    assert f[p.argmax()] == 11
    np.testing.assert_allclose(p[(9 <= f) & (f <= 14)].sum(), 2, atol=1e-6)
    np.testing.assert_allclose(p.sum(), 2.5, atol=1e-6)
    valid = packet(-13248)
    bad = valid[:-1] + bytes([valid[-1]^1])
    for data in (valid[:-1], bad, packet(-32768)):
        try:
            temperature(data)
        except ValueError:
            continue
        raise AssertionError('Принята неверная температура')
    np.testing.assert_allclose(temperature(valid), np.full(502, -75.), rtol=0, atol=1e-12)

    class Port:
        answers = iter([bad, valid])

        def reset_input_buffer(self):
            pass

        def write(self, request):
            assert request == b'J'

        def read(self, size):
            assert size == TEMP.size
            return next(self.answers)

    with TemporaryDirectory() as tmp:
        dest = Path(tmp)/'run.bin'
        read_temperature(Port(), dest)
        assert dest.with_suffix('.temp').read_bytes() == valid
    print('Проверки спектра, температуры и повтора при ошибке CRC пройдены')


if __name__ == '__main__':
    main()
