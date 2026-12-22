"""Меньший порог при малом запасе момента и ускоренный возврат после быстрого движения."""
from sharp import Sharp
from tuned import gains


class Recovery(Sharp):
    def __init__(self, pack, threshold=.45, index=3):
        super().__init__(pack)
        self.fast = gains(pack, index)
        self.normal = self.k
        self.threshold = threshold
        self.returning = False

    def __call__(self,x,p,v,w,cap):
        self.ratio = min(1.8, 1.4+2*cap)
        if abs(v)>self.threshold:
            self.returning = True
        if abs(x)<.03 and abs(v)<.05:
            self.returning = False
        self.k = self.fast if self.returning and abs(v)<.35 and x*v<0 else self.normal
        return super().__call__(x,p,v,w,cap)


if __name__ == '__main__':
    from replay import replay
    replay('recovery.csv', Recovery)
