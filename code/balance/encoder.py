"""Округление положения, разностная скорость и общий возраст пакета."""
from collections import deque
from math import sqrt
from balance import DT
from reserve_pilot import measure
from observer import Observer, Velocity


class Packet:
    def __init__(self,pack,step,age,factory,window=None,legacy=False):
        self.ctrl = (factory(pack,step,0 if legacy else age,window) if factory is Observer else factory(pack))
        self.step,self.age,self.legacy = step,age,legacy
        self.queue = deque([(0.,0.)]*age)
        self.prev = 0.
        self.n = 0
        self.error = self.raw_error = 0.

    def __call__(self,x,p,v,w,cap):
        count_x = round(x/self.step)*self.step if self.step else x
        speed = v if self.legacy else (count_x-self.prev)/DT
        self.prev = count_x
        self.queue.append((count_x,speed))
        pos,raw = self.queue.popleft()
        if self.legacy:
            pos = count_x
        if isinstance(self.ctrl,Observer):
            cmd = self.ctrl(pos,p,raw,w,cap)
            estimate = self.ctrl.v_hat
        else:
            from settle import Settle
            estimate = self.ctrl.sensor.update(pos,raw)
            cmd = Settle.__call__(self.ctrl,pos,p,estimate,w,cap)
        self.estimate = estimate
        self.n += 1
        self.error += (estimate-v)**2
        self.raw_error += (raw-v)**2
        return cmd


def trial(job):
    k,step,age,factory,window,legacy = job
    packet = Packet(k[0],step,age,factory,window,legacy)
    row = measure(k,lambda _:packet)
    return [*k,step,age,window or 0,factory.__name__,*row,packet.n,
            sqrt(packet.raw_error/packet.n),sqrt(packet.error/packet.n)]
