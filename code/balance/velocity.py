"""Проверка согласованности и причинная оценка скорости по двум каналам."""
from balance import DT
from settle import Settle


class VelocityFilter:
    def __init__(self, threshold=.0005, lead=.5, trust=.05):
        self.threshold = threshold
        self.lead = lead
        self.trust = trust
        self.x = None
        self.raw = self.mean = 0.
        self.hold = 0

    def update(self,x,v):
        if self.x is None:
            self.x,self.raw,self.mean = x,v,0.
            # Все сценарии запускаются из покоя.
            return 0.
        mean = (x-self.x)/DT
        # Средняя скорость относится к середине интервала. Перенос
        # на текущий отсчёт по изменению двух последовательных средних.
        predicted = mean + self.lead*(mean-self.mean)
        mismatch = abs(mean-.5*(v+self.raw))
        self.x,self.raw,self.mean = x,v,mean
        if mismatch > self.threshold:
            self.hold = 10
        if self.hold:
            self.hold -= 1
            return predicted + self.trust*(v-predicted)
        return v


class Velocity(Settle):
    def __init__(self,pack,**options):
        super().__init__(pack)
        self.sensor = VelocityFilter(**options)

    def __call__(self,x,p,v,w,cap):
        return super().__call__(x,p,self.sensor.update(x,v),w,cap)


if __name__ == '__main__':
    from reserve_run import replay
    replay('velocity.csv',Velocity)
