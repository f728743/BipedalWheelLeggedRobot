"""Сверка обоих регуляторов на каждом такте и при каждой доставке."""
from pathlib import Path
from cpp_coefficients import export
from cpp_run import Native
from force_run import Loop
from disturbances import experiment,levels,packs


class Both:
    def __init__(self,pack,encoder):
        self.py = Loop(pack) if encoder else Loop(pack,step=0,age=0)
        self.cpp = Native(pack,encoder)
        self.n = 0

    def __call__(self,*args):
        py,cpp = self.py(*args),self.cpp(*args)
        c,o = self.py.ctrl,self.cpp.out
        a = py,c.angle,c.x_hat,c.v_hat,c.force
        b = cpp,o.angle,o.position,o.velocity,o.force
        assert a==b,(self.n,a,b)
        self.n += 1
        return cpp

    def receive(self,*args):
        a,b = self.py.receive(*args),self.cpp.receive(*args)
        assert a==b,(self.n,a,b)
        return b


if __name__=='__main__':
    assert Path('cpp/models.inc').read_text()==export()
    total = 0
    for p in packs:
        for mode in (False,True):
            for e,values in levels.items():
                trial = Both(p,mode)
                experiment(p,.4,e,values[-1],1,controller=trial)
                total += trial.n
    print('Совпало тактов',total)


def packet_test():
    from force_jitter import Channel
    for p in packs:
        py = Channel(p,1500,2,'stamp')
        cpp = Native(p)
        for n in range(6000):
            x = .00001*(n%100)
            u = py(x,.001,0.,.002,.3)
            v = cpp.packet(py.local_x,.001,py.local_v,.002,py.ctrl.age,.3)
            assert u==v
            assert cpp.out.velocity==py.ctrl.v_hat and cpp.out.position==py.ctrl.x_hat
            assert cpp.out.force==py.ctrl.force and cpp.out.angle==py.ctrl.angle
        assert py.repeated and py.dropped
    # Ошибочные данные не сдвигают историю.
    a,b = Native('Tattu'),Native('Tattu')
    for loop in (a,b):
        loop.packet(0.,0.,0.,0.,0,.3)
    for x,age,cap in [(0.,65,.3),(0.,2,.3),(float('nan'),0,.3),(0.,0,0.)]:
        try:
            a.packet(x,.01,0.,.1,age,cap)
        except ValueError:
            continue
        raise AssertionError((x,age,cap))
    for i in range(100):
        args = (.001*i,.01,.2,.1,0,.3)
        assert a.packet(*args)==b.packet(*args)
        assert a.out.velocity==b.out.velocity


if __name__=='__main__':
    packet_test()
    print('Проверки пакетов пройдены')
