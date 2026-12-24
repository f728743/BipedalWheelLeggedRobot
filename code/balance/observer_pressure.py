"""Ошибка текущей скорости при давлении 4 Н в 30 парах Tattu."""
import csv
import numpy as np
from encoder_grid import Shared,Velocity,Observer
from disturbances import experiment
from reserve_compare import passed,read


class Trace(Shared):
    def __init__(self,factory):
        super().__init__('Tattu',factory)
        self.trace = []

    def __call__(self,x,p,v,w,cap):
        cmd = super().__call__(x,p,v,w,cap)
        self.trace.append(self.estimate-v)
        return cmd


if __name__ == '__main__':
    with open('observer_pressure.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('seed version relative cutoff end_s before_rmse load_rmse load_bias peak_mps'.split())
        for factory in (Velocity,Observer):
            log = read('encoder_'+factory.__name__.lower()+'.csv')
            for seed in range(30):
                k = 'Tattu',.3,'pressure_N',4.,seed
                ctrl = Trace(factory)
                tr,_ = experiment(*k,controller=ctrl)
                assert tr[-1,0]==float(log[k]['end_s'])
                assert max(abs(tr[:,3]))==float(log[k]['peak_mps'])
                errors = np.array(ctrl.trace,dtype=float)
                assert len(errors)>=300
                # Окна 0,5–1,0 и 1,1–1,5 с, до отсечки во всех парах.
                out.writerow([seed,factory.__name__,int(passed(log[k])),int(abs(tr[-1,2])>=30),
                              tr[-1,0],np.sqrt(np.mean(errors[100:200]**2)),
                              np.sqrt(np.mean(errors[220:300]**2)),
                              np.mean(errors[220:300]),max(abs(tr[:,3]))])
