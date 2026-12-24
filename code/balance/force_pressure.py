"""Ошибка до и во время действия силы, до первой отсечки в группе."""
import csv
import numpy as np
from force_run import Loop
from observer import Observer
from disturbances import experiment
from reserve_compare import passed,read


class Trace(Loop):
    def __init__(self,old):
        super().__init__('Tattu',backup=False)
        if old:
            self.ctrl = Observer('Tattu',self.step,2)
        self.trace = []

    def __call__(self,x,p,v,w,cap):
        cmd = super().__call__(x,p,v,w,cap)
        self.trace.append((self.ctrl.v_hat-v,getattr(self.ctrl,'force',np.nan)))
        return cmd


if __name__ == '__main__':
    with open('force_pressure.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('seed version relative cutoff end_s before_rmse load_rmse load_bias before_N load_N peak_mps'.split())
        for version,file in [('Observer','encoder_observer.csv'),('Force','force_encoder.csv')]:
            log = read(file)
            for seed in range(30):
                k = 'Tattu',.3,'pressure_N',4.,seed
                ctrl = Trace(version=='Observer')
                tr,_ = experiment(*k,controller=ctrl)
                assert tr[-1,0]==float(log[k]['end_s'])
                assert max(abs(tr[:,3]))==float(log[k]['peak_mps'])
                errors,forces = np.array(ctrl.trace).T
                assert len(errors)>=300
                out.writerow([seed,version,int(passed(log[k])),int(abs(tr[-1,2])>=30),
                              tr[-1,0],np.sqrt(np.mean(errors[100:200]**2)),
                              np.sqrt(np.mean(errors[220:300]**2)),np.mean(errors[220:300]),
                              np.mean(forces[100:200]),np.mean(forces[220:300]),max(abs(tr[:,3]))])
