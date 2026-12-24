"""Проверки причинности наблюдателя и симуляционной модели приёмника."""
from math import isclose
from force import Force, DT
from local_control import Backup
from force_jitter import Channel
from imperfections import mix
import numpy as np


def force_test():
    for sign in (-1,1):
        ctrl = Force('Tattu',.0001,2)
        ctrl.history.extend([0.,0.])
        a = sign*4/ctrl.mass_factor
        j = -1
        for n in range(250):
            # Синтетическая траектория без округления. Повторяем отсчёты
            # и пропускаем некоторые метки, сохраняя порядок.
            j = max(j,n-(n%5))
            ctrl.age = n-j
            old = ctrl.force
            x,v = ctrl.estimate(.5*a*(j*DT)**2,0.,999.,0.)
            if n%5:
                assert ctrl.force==old
            if n>200:
                assert isclose(ctrl.force,4*sign,abs_tol=1e-5)
                assert isclose(x,.5*a*(n*DT)**2,abs_tol=1e-7)
                assert isclose(v,a*n*DT,abs_tol=1e-7)


def channel_test():
    loop = Channel('Tattu',0,2,'stamp')
    loop.delays = [4,0,1,1,2,1,1]
    for n,stamp in enumerate([-1,1,1,2,3,3,5]):
        loop(.001*n,0.,99.,0.,.3)
        assert loop.last==stamp
        assert loop.local_x==.001*max(0,stamp)
        assert loop.ctrl.age==n-stamp
    assert loop.dropped==2


def backup_test():
    backup = Backup('Tattu')
    for n in range(8):
        u = backup.update(n,n in (1,7),.02,0.,.1,0.,1.,.096)
        assert abs(u)<=.096
        assert (u==.02)==(n<4 or n==7)
    assert backup.used==3
    # В штатной сетке проверяем интервалы между принятыми командами
    # для каждого seed, включая перестановки и совпадения времени.
    for seed in range(30):
        timing = np.random.SeedSequence(seed).spawn(3)[1]
        jitter = mix.jitter_ms//5
        arr = np.arange(6000)+mix.delay_ms//5+np.random.default_rng(timing).integers(-jitter,jitter+1,6000)
        pending = {t:i for i,t in enumerate(arr)}
        last,seen = -1,0
        for n in range(6000):
            if pending.get(n,-1)>last:
                last,seen = pending[n],n
            assert n-seen<3


if __name__=='__main__':
    force_test()
    channel_test()
    backup_test()
    print('OK')
