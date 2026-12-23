"""Плавное включение отложенной компенсации после накопления истории."""
from adaptive import Adaptive
from balance import DT


class Smooth(Adaptive):
    def __init__(self, pack, tau=6.):
        super().__init__(pack)
        self.alpha = DT/(tau+DT)
        self.deferred = False
        self.filtered_angle = self.filtered_support = 0.
        self.request = self.reserve = 0.

    def observe(self, p, v, w, cap):
        # Решение о запасе принимает исходный наблюдатель по полной цели.
        self.target, self.support = self.request, self.reserve
        super().observe(p, v, w, cap)
        self.request, self.reserve = self.target, self.support
        if len(self.history) == 1:
            self.deferred = self.target == 0.
        if self.deferred:
            self.filtered_angle += self.alpha*(self.target-self.filtered_angle)
            self.filtered_support += self.alpha*(self.support-self.filtered_support)
            self.target, self.support = self.filtered_angle, self.filtered_support
