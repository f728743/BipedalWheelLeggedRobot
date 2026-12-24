from itertools import product
from multiprocessing import get_context
from speed_errors import scenarios,packs
from encoder import trial,Observer
import csv
from reserve_run import fields

header = 'pack cap_Nm offset_mm slope_deg seed step_m age_ticks window version relative error_deg tail_m tail_mps'.split()+fields+['steps','raw_rmse','estimate_rmse']


if __name__ == '__main__':
    cases = [(p,*scenario,s) for p,scenario,s in product(packs,scenarios,range(1300,1303))]
    windows = (2,3,4,5,6,8)
    with get_context('spawn').Pool(6) as pool, open('observer_pilot.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(header)
        rows = pool.map(trial,product(cases,[.0001],[2],[Observer],windows,[False]))
        out.writerows(rows)
        for n in windows:
            g=[r for r in rows if r[7]==n]
            print(n,sum(r[9]=='pass' for r in g),sum(r[9]=='cutoff' for r in g),max(r[12] for r in g),sum(r[-1] for r in g)/len(g))
