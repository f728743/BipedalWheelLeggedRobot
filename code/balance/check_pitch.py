"""Геометрия тангажа и блокировки в сохранённых записях без обращения к USB."""
from pathlib import Path

import numpy as np
from pitch import angles, integrated, recording, summarize


def test_axes():
    for vertical in range(3):
        for direction in (-1, 1):
            zero = np.eye(3)[vertical]*8192*direction
            for axis in set(range(3)) - {vertical}:
                theta = np.array([0, 5, -5, 10, -10])
                a = np.radians(theta)[:, None]
                samples = zero*np.cos(a) + np.cross(zero, np.eye(3)[axis])*np.sin(a)
                tilt = angles(zero, samples)
                np.testing.assert_allclose(tilt[:, axis], theta, atol=1e-10)
                assert np.isnan(tilt[:, vertical]).all()
                assert (tilt[:, 3-vertical-axis] == 0).all()
    path = Path(__file__).with_name('imu_repeat3c.csv')
    data = np.genfromtxt(path, delimiter=',', skip_header=1)[:, 1:7]
    observed = angles(data[:400].mean(axis=0), data[-400:].mean(axis=0))
    np.testing.assert_allclose(observed[[0, 2]], [4.28967, .29727], atol=.00001)


def test_locked():
    for name, count, tick, reason in [('bad_zero', 28289, 399, 512),
                                      ('jump', 3498, 9, 256 | 4),
                                      ('interrupted', 24398, 20813, 256 | 4),
                                      ('raw', 24199, 1170, 256 | 4),
                                      ('repeat', 21495, 19248, 256 | 4)]:
        rows = recording(name)
        assert len(rows) == count
        flags = rows[:, -1].astype(int) & 8191
        assert flags[tick] == reason | 32 | 16
        assert np.array_equal((flags & 32) != 0, np.arange(count) >= tick)
        active = (np.arange(count) >= 400) & (np.arange(count) < tick)
        assert np.array_equal((flags & 4096) != 0, active)
        assert not rows[~active, 6:9].any()
        print(name, 'блокировка', tick, 'флаги', flags[tick], 'кадров', count)


if __name__ == '__main__':
    test_axes()
    samples = np.zeros((600, 6))
    samples[:, 3:6] = [30, -10, 40]
    samples[400:, 3] += 655
    np.testing.assert_allclose(integrated(samples)[-1], [655*250/32768, 0, 0])
    test_locked()
    rows = recording('repeat')
    summaries = list(summarize(rows, [(14900, 15500, 5), (17400, 18000, -5), (20200, 20800, 0)]))
    assert summaries[0][-3] > 0 > summaries[1][-3]
    assert summaries[2][-3:] == ['', '', '']
    with np.testing.assert_raises(ValueError):
        list(summarize(rows, [(19200, 19300, 0)]))
    print('Проверки проекций пройдены')
