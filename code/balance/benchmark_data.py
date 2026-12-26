"""Записи входов MuJoCo, эталон Python и вариант float для автономного теста."""
from pathlib import Path
import re
from force_run import Loop
from disturbances import experiment

build = Path('cpp/build')


class Record(Loop):
    def __init__(self,pack,encoder):
        super().__init__(pack,step=.0001 if encoder else 0,age=2 if encoder else 0)
        self.rows = []

    def __call__(self,*args):
        self.command = super().__call__(*args)
        return self.command

    def apply(self,n,fresh,held,p,w,cap):
        applied = super().apply(n,fresh,held,p,w,cap)
        c = self.ctrl
        self.rows.append([self.local_x,p,self.local_v,w,held,int(fresh),
                          self.command,applied,c.angle,c.x_hat,c.v_hat,c.force])
        return applied


def generate():
    build.mkdir(exist_ok=True)
    # Отдельное пространство имён для варианта с одинарной точностью.
    code = Path('cpp/force.cpp').read_text().replace('#include "force.hpp"',Path('cpp/force.hpp').read_text())
    code = code.replace('#include "models.inc"',Path('cpp/models.inc').read_text())
    code = code.replace('namespace balance','namespace single').replace('double','float')
    code = re.sub(r'(?<![\w.])(\d+\.\d*|\.\d+)(?![\w.])',r'\1f',code)
    (build/'single.hpp').write_text(code)
    with (build/'records.inc').open('w') as f:
        for index,(pack,enc,event,level,seed) in enumerate([
                ('Tattu',False,'offset_mm',20,1),('Molicel',False,'push_loss_ms',200,4),
                ('Tattu',True,'pressure_N',4,2),('Molicel',True,'push_loss_ms',200,4)]):
            loop = Record(pack,enc)
            experiment(pack,.3,event,level,seed,controller=loop)
            assert len(loop.rows)>=1000
            print(f'static const Row data{index}[] = {{',file=f)
            for row in loop.rows[:1000]:
                print('{'+','.join(map(str,row))+'},',file=f)
            print('};',file=f)


if __name__=='__main__':
    generate()
