"""Ограничение вклада скорости и позиции при быстром движении."""
from tuned import Controller


class Sharp(Controller):
    def __init__(self,pack,ratio=1.8):
        super().__init__(pack)
        self.ratio = ratio

    def __call__(self,x,p,v,w,cap):
        if cap <= 0:
            return 0.
        scale = max(1.,abs(v)/(self.ratio*cap))
        return super().__call__(x/scale,p,v/scale,w,cap)


if __name__ == '__main__':
    from replay import replay
    replay('sharp.csv', Sharp)
