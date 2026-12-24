"""Оценка скорости и положения по отсчётам энкодера и текущей IMU."""
from collections import deque
from balance import DT
from velocity import Velocity, Settle


class Observer(Velocity):
    def __init__(self, pack, step=0., age=0, window=None):
        super().__init__(pack)
        if step<0 or age<0 or not isinstance(age,int):
            raise ValueError('Ожидаются неотрицательные шаг в метрах и возраст в тактах')
        self.step,self.age = step,age
        self.window = 4 if window is None else window
        if not isinstance(self.window,int) or self.window < 1:
            raise ValueError("Окно должно содержать хотя бы один такт")
        self.positions = deque(maxlen=self.window+1)
        self.model = deque(maxlen=age+self.window+1)
        self.pitch_integral = self.distance = self.last = 0.
        self.v_hat = self.x_hat = 0.

    def estimate(self,x,p,v,w):
        if not (self.step or self.age):
            return x,self.sensor.update(x,v)
        # b описывает изменение скорости с точностью до вклада
        # постоянного равновесного угла и начальных условий.
        self.pitch_integral += DT*p
        b = (self.pitch_integral-self.cw*w)/self.cv
        self.distance += .5*DT*(self.last+b)
        self.last = b
        self.model.append(self.distance)
        if len(self.model)<=self.age:
            return x,0.
        self.positions.append(x)
        n = len(self.positions)-1
        if not n:
            return x,0.
        delta = self.model[-1-self.age]-self.model[0]
        residual = (x-self.positions[0]-delta)/(n*DT)
        drift = -self.request/self.cv
        velocity = b+residual+drift*(self.age+.5*n)*DT
        position = x+(self.distance-self.model[-1-self.age])
        position += (velocity-b-.5*drift*self.age*DT)*self.age*DT
        return position,velocity

    def __call__(self,x,p,v,w,cap):
        self.x_hat,self.v_hat = self.estimate(x,p,v,w)
        return Settle.__call__(self,self.x_hat,p,self.v_hat,w,cap)


if __name__ == '__main__':
    from reserve_run import replay
    replay('observer.csv',Observer)
