"""Модель отдельного регулятора приёмника с локальными датчиками."""
from balance import DT
from tuned import gains


class Backup:
    def __init__(self,pack,timeout=3):
        self.k = gains(pack,2)
        self.speed_weight = 1.
        self.timeout = timeout
        self.pitch = self.w = 0.
        self.last = 0
        self.used = 0

    def update(self,n,fresh,held,x,p,v,w,cap):
        predicted = self.pitch+.5*DT*(self.w+w)
        self.pitch = predicted+.06*(p-predicted)
        self.w = w
        if fresh:
            self.last = n
        if n-self.last<self.timeout:
            return held
        self.used += 1
        a,b,c,d = self.k
        u = -(a*x+b*self.pitch+self.speed_weight*c*v+d*w)
        return max(-cap,min(cap,u))
