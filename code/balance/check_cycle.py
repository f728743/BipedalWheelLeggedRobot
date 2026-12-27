"""Проверка регистрации и анализа без подключения к USB."""
from io import BytesIO
from pathlib import Path
import zlib
from cycle_read import decode, recover, FRAME, COUNT
from cycle_stats import load, check


def reject(data):
    try:
        load(data)
    except ValueError:
        return
    raise AssertionError('Повреждение журнала не обнаружено')


def test_recovery(data):
    class Replay:
        dropped = False

        def write(self, request):
            indices = [int(q[1:]) for q in request.splitlines()]
            self.reply = b''.join(data[i*FRAME.size:(i+1)*FRAME.size] for i in indices)
            if not self.dropped:
                self.reply = self.reply[1:]
                self.dropped = True

        def read(self, n):
            return self.reply[:n]

    # Моделируем оба разрыва первой попытки и ещё одну потерю байта при дозапросе.
    records = {}
    for start, stop in [(0, 54144), (56224, 83724), (92905, COUNT)]:
        decode(bytearray(data[start*FRAME.size:stop*FRAME.size]), records)
    assert len(records) == COUNT - 11261
    recover(Replay(), records, BytesIO())
    assert b''.join(records[i] for i in range(COUNT)) == data


def test(data):
    size = FRAME.size
    first, second, third = (data[i*size:(i+1)*size] for i in range(3))
    broken = bytearray(second)
    broken[12] ^= 1
    buf = bytearray(b'noise')
    records = {}
    for packet in [first, broken, third]:
        for pos in range(0, size, 7):
            buf.extend(packet[pos:pos+7])
            decode(buf, records)
    assert records == {0: first, 2: third}
    decode(bytearray(second), records)
    assert b''.join(records[i] for i in range(3)) == data[:3*size]

    reject(data[:-1])
    reject(data + first)
    reject(first + broken + data[2*size:])
    reject(first + first + data[2*size:])

    # Изменённый выход с корректной транспортной CRC должен отклонить эталон.
    changed = bytearray(data)
    offset = len(changed) - size
    row = list(FRAME.unpack_from(changed, offset))
    row[9] = .01 if row[9] < 0 else -.01
    row[-1] = zlib.crc32(FRAME.pack(*row)[:-4])
    FRAME.pack_into(changed, offset, *row)
    try:
        check(load(changed))
    except ValueError as exc:
        if str(exc) != 'Расхождение с Python':
            raise
    else:
        raise AssertionError('Подмена момента не обнаружена')


if __name__ == '__main__':
    data = Path('cycle/run.bin').read_bytes()
    test_recovery(data)
    test(data)
    print('Проверки журнала пройдены, подмена обнаружена')
