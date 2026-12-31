"""Проверки модели ускорения, меток времени, причинности и воспроизводимости."""
from math import isclose
from balance import DT, R, mj
from margin import system, packs
from imu_age import Timed, Projection
from imu_age_compare import load
from imu_age_run import trial


def acceleration():
    # Независимая сверка с мгновенными ускорениями MuJoCo около вертикали.
    for pack in packs:
        m = system(pack)[0]
        pred = Projection(pack, 1, 0)
        for p, u, f in ((1e-6, 0., 0.), (0., .1, 0.), (0., 0., 4.)):
            d = mj.MjData(m)
            d.qpos[1] = p
            d.qfrc_applied[:] = (2*u/R, -2*u)
            d.xfrc_applied[2, 0] = f
            mj.mj_forward(m, d)
            pred.commands[0] = u
            _, _, v, w = pred.advance(0., p, 0., 0., f)
            for estimate, actual in zip((v/DT, w/DT), d.qacc):
                assert isclose(estimate, actual, rel_tol=1e-9), (estimate, actual)


def stamps():
    for age in range(5):
        c = Timed('Tattu', age, 'align')
        for n in range(12):
            c(n*.001, 0., 99., n*.01, .3)
            assert c.ctrl.rate == max(0, n-age)*.01
            assert c.ctrl.age == max(0, 2-age)
            assert isclose(c.local_x, max(0, n-2)*.001)
            if n >= max(2,age):
                assert isclose(c.ctrl.samples[-1][1], (n-max(2, age))*.001)
    for lag in (1, 2, 3):
        q = Projection('Molicel', 2, lag)
        # Первая команда выбирает зазор, вторая даёт ненулевой момент.
        q.sent(.1)
        q.sent(.1)
        for i in range(lag+3):
            assert (q.advance(0., 0., 0., 0.)[2] != 0.) == (lag <= i < lag+2)
            q.sent(0.)


def causal():
    a, b = [Timed('Tattu', 2, 'dual') for _ in range(2)]
    for n in range(10):
        # На последних двух тактах меняются только ещё недоступные измерения.
        u = a(0., 0., 0., 0., .2)
        z = float(n >= 8)
        assert u == b(z, z, 10., z, .2)
        assert a.receive(n, False, 0., 0., 0., .2) == b.receive(n, False, 0., z, z, .2)
    assert a.local.used > 0
    for age in (-1, 5, 1.5):
        try:
            Timed('Tattu', age)
        except ValueError:
            continue
        raise AssertionError(age)


def replay():
    data = load()
    checked = set()
    for job, row in data.items():
        group, age, mode, lag, k = job
        tag = group, mode, lag
        if age != 2 or tag in checked:
            continue
        result = trial(job)
        assert list(map(str, result[10:])) == list(row.values())[10:], job
        assert result[4] == int(row['backup_ticks'])
        checked.add(tag)
    print('Проверено записей', len(data), 'повторено запусков', len(checked))


if __name__ == '__main__':
    acceleration()
    stamps()
    causal()
    replay()
