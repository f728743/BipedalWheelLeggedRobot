"""Новые seed, обратный знак, сочетания факторов и постоянная сила после старта."""
from math import asin, atan2, degrees, hypot
from itertools import product
from adaptive_run import equilibrium, Adaptive, Recovery, R, packs, csv, np
from disturbances import plant, system, mix, simulate


def check(pack, dx, slope, force, seed, factory):
    m = plant(pack, dx, slope)
    ctrl = factory(pack)
    eq = equilibrium(pack, dx, slope)
    if force:
        assert dx == slope == 0
        # F действует горизонтально на центр масс до конца прогона.
        weight = (packs[pack]-.9)*9.81
        eq = -degrees(atan2(force,weight)+asin(R*force/(.18*hypot(force,weight))))
    tr = simulate(m, system(pack)[1], mix, seed, .4, angle=0, force=force,
                  ticks=5800, controller=ctrl)
    start = 2000 if force else 600
    tail = tr[start-1:]
    if abs(tr[-1,2]) >= 30:
        return ['cutoff',tr[-1,0],eq,None,None,None,None]
    error = max(abs(tail[:,2]-eq))
    x,v = np.max(abs(tail[:,[1,3]]),axis=0)
    ok = error <= 1 and x <= .1 and v <= .05
    return ['pass' if ok else 'fail',tr[-1,0],eq,degrees(getattr(ctrl,'angle',0)),error,x,v]


if __name__ == '__main__':
    cases = [(-10,0,0),(0,-4,0),(-10,-4,0),(-10,4,0),(0,0,1),(0,0,-1)]
    with open('adaptive_validation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack offset_mm slope_deg force_N seed version relative end_s eq_deg estimate_end_deg error_deg tail_m tail_mps'.split())
        for pack,case,seed,factory in product(packs,cases,[*range(600,605),*range(700,705)],(Recovery,Adaptive)):
            out.writerow([pack,*case,seed,factory.__name__,*check(pack,*case,seed,factory)])
