"""Оценка общего статического наклона по балансу импульса."""
import math
from collections import deque
from balance import DT, R
from margin import packs
from recovery import Recovery


class Adaptive(Recovery):
    half = 20  # 100 мс при 200 Гц
    slew = .2  # рад/с

    def __init__(self, pack):
        super().__init__(pack)
        total = packs[pack]
        m, h = total - .9, .18
        self.linear = (total+.25)*R/2
        self.angular = m*h*R/2
        self.cv = (R*(total+.25) + m*h)/(m*9.81*h)
        self.cw = (.13**2 + h*h + R*h)/(9.81*h)
        self.angle = self.target = self.support = 0.
        self.n = 0
        self.sum_p = self.sum_diff = self.sum_u = 0.
        self.history = deque(maxlen=15)

    def observe(self, p, v, w, cap):
        momentum = self.linear*v + self.angular*w
        if not self.n:
            self.initial = momentum
            self.sum_u = 0.
        self.sum_p += DT*p
        residual = self.sum_p - self.cv*v - self.cw*w
        self.sum_diff += residual if self.n >= self.half else -residual
        self.n += 1
        if self.n < 2*self.half:
            return

        estimate = self.sum_diff/(self.half**2*DT)
        # Приближённый момент удержания по командам между отсчётами.
        load = (self.sum_u - (momentum-self.initial)/DT)/(self.n-1)
        self.n = 0
        self.sum_p = self.sum_diff = 0.
        self.history.append(estimate)
        if len(self.history) not in (1, self.history.maxlen):
            return
        if max(self.history)-min(self.history) >= math.radians(.8):
            return
        mean = sum(self.history)/len(self.history)
        # При малом запасе сохраняем Recovery. Граница для больших
        # отклонений ограничивает переходный процесс при старте.
        if not self.target and (abs(load) > .6*cap or abs(mean) > .45*cap):
            return
        self.target = max(-.12,min(.12,mean)) if abs(mean) > .003 else 0.
        self.support = abs(load)/5 if self.target else 0.

    def __call__(self, x, p, v, w, cap):
        self.observe(p, v, w, cap)
        old = self.angle
        self.angle += max(-self.slew*DT,min(self.slew*DT,self.target-old))
        # Переносим состояние фильтра в новую систему отсчёта.
        self.pitch += old-self.angle
        self.trim_margin = max(abs(self.angle), self.support)
        cmd = super().__call__(x,p-self.angle,v,w,cap)
        self.sum_u += cmd
        return cmd
