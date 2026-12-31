"""Два варианта датчика, приёмник и независимый контроль возраста команд."""
from balance import DT
from collections import deque
from force import Force
from local_control import Backup


class Loop:
    controller = Force

    def __init__(self,pack,step=.0001,age=2,backup=True,compensation=1.,timeout=3):
        self.step = step
        self.queue = deque([(0.,0.)]*age)
        self.previous = 0.
        self.ctrl = self.controller(pack,step,age,compensation=compensation)
        self.local = Backup(pack,timeout) if backup else None
        if self.local and step:
            self.local.speed_weight = .9
        self.receive = self.apply if backup else None

    @property
    def angle(self):
        return self.ctrl.angle

    def __call__(self,x,p,v,w,cap):
        if self.step:
            pos = round(x/self.step)*self.step
            self.queue.append((pos,(pos-self.previous)/DT))
            self.previous = pos
            x,v = self.queue.popleft()
        self.local_x,self.local_v = x,v
        return self.ctrl(x,p,v,w,cap)

    def apply(self,n,fresh,held,p,w,cap):
        return self.local.update(n,fresh,held,self.local_x,p,self.local_v,w,cap)


def exact(pack):
    return Loop(pack,step=0,age=0)


if __name__ == '__main__':
    from reserve_run import replay
    replay('force_exact.csv',exact)
