"""Ускоренный ввод большой начальной поправки после проверки запаса."""
from smooth import Smooth
from balance import DT


class Early(Smooth):
    def observe(self, p, v, w, cap):
        super().observe(p, v, w, cap)
        if self.n == 0:
            self.slew = Smooth.slew
            if len(self.history) == 1 and self.target:
                # Плавно повышаем предел, если при обычной скорости
                # ввод занял бы от двух до двух с половиной блоков.
                block = 2*self.half*DT
                duration = abs(self.target)/Smooth.slew
                weight = min(1., max(0., (duration/block-2.)/.5))
                self.slew += weight*(.6-Smooth.slew)


if __name__ == '__main__':
    from smooth_run import replay
    replay('early.csv', Early)
