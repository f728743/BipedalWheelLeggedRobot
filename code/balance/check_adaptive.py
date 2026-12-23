"""Проверка расчётной опоры в нелинейной модели и дополнительных пар."""
import csv
import math
from itertools import product
from balance import mj, R, step, np
from disturbances import plant, levels, packs
from adaptive_run import equilibrium


def stationary(pack, dx, slope, angle, force=0):
    m = plant(pack, dx, slope)
    d = mj.MjData(m)
    d.qpos[1] = math.radians(angle)
    d.xfrc_applied[2,0] = force
    torque = R*(packs[pack]*9.81*math.sin(math.radians(slope))-force)/2
    state = step(m,d,torque)
    np.testing.assert_allclose(state,[0,math.radians(angle),0,0],atol=1e-12)


def verify():
    for pack,dx,slope in product(packs,[0,*levels['offset_mm']],[0,*levels['slope_deg']]):
        stationary(pack,dx,slope,equilibrium(pack,dx,slope))
    with open('adaptive_validation.csv') as f:
        rows = list(csv.DictReader(f))
    cases = [(-10,0,0),(0,-4,0),(-10,-4,0),(-10,4,0),(0,0,1),(0,0,-1)]
    seeds = [*range(600,605),*range(700,705)]
    expected = set(product(packs,cases,seeds,('Recovery','Adaptive')))
    for r in rows:
        dx,slope,force = (int(r[k]) for k in ('offset_mm','slope_deg','force_N'))
        expected.remove((r['pack'],(dx,slope,force),int(r['seed']),r['version']))
        assert float(r['end_s']) == 30 and r['relative'] != 'cutoff'
        eq = float(r['eq_deg'])
        stationary(r['pack'],dx,slope,eq,force)
        ok = float(r['error_deg']) <= 1 and float(r['tail_m']) <= .1 and float(r['tail_mps']) <= .05
        assert ok == (r['relative']=='pass')
        if r['version']=='Adaptive':
            assert abs(float(r['estimate_end_deg'])-eq) < .041
    assert not expected


if __name__ == '__main__':
    verify()
