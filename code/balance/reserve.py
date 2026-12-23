"""Предварительная оценка большой поправки и ограничение пускового момента."""
from early import Early
from adaptive import Adaptive


class Reserve(Early):
    def __init__(self, pack, half=8, rate=.25, fraction=.9, ceiling=.32):
        super().__init__(pack)
        self.preview = Adaptive(pack)
        self.preview.half = half
        self.rate_limit = rate
        self.fraction = fraction
        self.ceiling = ceiling
        self.start_angle = self.start_support = 0.

    def observe(self,p,v,w,cap):
        # Два наблюдателя получают одну историю фактически выданных команд.
        if self.preview is not None:
            self.preview.sum_u = self.sum_u
            self.preview.observe(p,v,w,cap)
            if self.preview.history:
                if abs(self.preview.target) >= .085:
                    self.start_angle = self.preview.target
                    self.start_support = self.preview.support
                self.preview = None
        super().observe(p,v,w,cap)
        if self.start_angle:
            # До первого полного блока не меняем внутреннюю цель Smooth.
            if not self.history:
                self.target = self.start_angle
                self.support = self.start_support
            self.slew = self.rate_limit
            if len(self.history)>=5:
                self.start_angle = 0.
                self.slew = Early.slew

    def __call__(self,x,p,v,w,cap):
        cmd = super().__call__(x,p,v,w,cap)
        if not self.start_angle:
            return cmd
        limit = min(cap*self.fraction,self.ceiling)
        limited = max(-limit,min(limit,cmd))
        self.sum_u += limited-cmd
        return limited


if __name__ == '__main__':
    from reserve_run import replay
    replay('reserve.csv',Reserve)
