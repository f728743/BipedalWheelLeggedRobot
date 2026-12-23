"""Возврат к позиции после большой начальной поправки."""
from functools import lru_cache
from reserve import Reserve
from balance import DT
from tuned import gain,system,weights


@lru_cache(None)
def position_gain(pack,weight):
    return tuple(map(float,gain(system(pack)[0],(weight,*weights[2][1:]))))


class Settle(Reserve):
    def __init__(self,pack,weight=64, duration=.25):
        super().__init__(pack)
        self.initial_gain = self.normal
        self.steps = round(duration/DT)
        self.remaining = 0
        self.return_gain = position_gain(pack,weight)

    def observe(self,p,v,w,cap):
        starting = self.start_angle
        super().observe(p,v,w,cap)
        # С нового такта после снятия пускового ограничения.
        if starting and not self.start_angle:
            self.remaining = self.steps
            if not self.steps:
                self.normal = self.return_gain
        if self.remaining:
            self.remaining -= 1
            a = self.remaining/self.steps
            self.normal = tuple(y+a*(x-y) for x,y in zip(self.initial_gain,self.return_gain))


if __name__ == '__main__':
    from reserve_run import replay
    replay('settle.csv',Settle)
