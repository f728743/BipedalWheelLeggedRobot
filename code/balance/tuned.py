"""LQR с фильтром, медленной компенсацией постоянного смещения и переменным пределом."""
from functools import lru_cache
from balance import gain, DT
from disturbances import system

weights = [(10,100,4,1),(24,100,5,.45),(14,100,4,1),(18,100,4,1),(20,100,5,1)]


@lru_cache(None)
def gains(pack,index):
    return tuple(map(float,gain(system(pack)[0],weights[index])))


class Controller:
    def __init__(self,pack,index=2,integral=True,adaptive=True,filtered=True):
        self.k = gains(pack,index)
        self.base = gains(pack,0)
        self.integral = integral
        self.adaptive = adaptive
        self.filtered = filtered
        self.trim_margin = 0.
        self.bias = 0.
        self.pitch = self.rate = 0.

    def __call__(self,x,p,v,w,cap):
        a,b,c,d = self.k
        # Прогноз по гироскопу и коррекция измеренным углом.
        predicted = self.pitch + .5*DT*(self.rate+w)
        self.pitch = predicted + .06*(p-predicted) if self.filtered else p
        self.rate = w
        u = -(a*x + b*self.pitch + c*v + d*w) + self.bias
        if abs(self.pitch)>.025 or abs(w)>.15:
            a0,b0,c0,d0 = self.base
            slow = -(a0*x+b0*self.pitch+c0*v+d0*w)+self.bias
            blend = min(1.,max((abs(self.pitch)-.025)/.04,(abs(w)-.15)/.25))
            u += blend*max(0.,min(1.,(.38-abs(x))/.15))*(slow-u)
        limit = cap
        if self.adaptive:
            limit = min(cap,.075+5*(abs(self.pitch)+self.trim_margin)+.9*abs(v)+.5*abs(w))
        if self.integral and abs(u)<limit and abs(v)<.04 and abs(w)<.08:
            self.bias = max(-.65,min(.65,self.bias-.55*a*x*DT))
        return max(-limit,min(limit,u))
