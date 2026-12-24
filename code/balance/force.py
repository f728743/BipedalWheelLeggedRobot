"""Компенсация продольной силы по изменению невязки баланса импульса."""
from collections import deque
from observer import Observer
from balance import DT, R
from margin import packs


class Force(Observer):
    def __init__(self,pack,step=0.,age=0,window=4,compensation=1.):
        super().__init__(pack,step,age,window)
        self.compensation = compensation
        self.mass_factor = self.cv*(packs[pack]-.9)*9.81*.18/(R+.18)
        self.tick = -1
        self.samples = deque()
        self.path = deque(maxlen=65)
        self.initial_offset = None
        self.force = self.extra = 0.

    def estimate(self,x,p,v,w):
        if not (self.step or self.age):
            return super().estimate(x,p,v,w)
        if not 0<=self.age<self.path.maxlen:
            raise ValueError("Возраст пакета вне истории IMU")
        self.tick += 1
        self.pitch_integral += DT*p
        b = (self.pitch_integral-self.cw*w)/self.cv
        self.distance += .5*DT*(self.last+b)
        self.last = b
        self.path.append(self.distance)
        j = self.tick-self.age
        if j<0:
            return x,0.
        fresh = not self.samples or self.samples[-1][0]<j
        if fresh:
            self.samples.append((j,x,self.path[-1-self.age]))
        elif j<self.samples[-1][0]:
            raise ValueError("Устаревший пакет должен быть отброшен приёмником")
        while len(self.samples)>2 and self.samples[1][0]<=j-2*self.window:
            self.samples.popleft()
        if len(self.samples)<2:
            return x,0.
        mid = next((r for r in reversed(self.samples) if r[0]<=j-self.window),self.samples[0])
        n = j-mid[0]
        residual = (x-mid[1]-(self.samples[-1][2]-mid[2]))/(n*DT)
        drift = -self.request/self.cv
        first = self.samples[0]
        if self.initial_offset is None and len(self.history)>=2:
            self.initial_offset = sum(self.history)/len(self.history)
        if fresh and first[0]<mid[0] and self.initial_offset is not None:
            earlier = (mid[1]-first[1]-(mid[2]-first[2]))/((mid[0]-first[0])*DT)
            delta = 2*(residual-earlier)/((j-first[0])*DT)-drift
            self.extra += .35*(delta-self.extra)
            self.force = self.mass_factor*self.extra
        # Большая начальная нагрузка без принятой поправки неоднозначна.
        if abs(self.force)>1.4 and abs(self.initial_offset-self.request)<.02:
            drift += self.compensation*self.extra
        velocity = b+residual+drift*(self.age+.5*n)*DT
        position = x+(self.distance-self.path[-1-self.age])
        position += (velocity-b-.5*drift*self.age*DT)*self.age*DT
        return position,velocity
