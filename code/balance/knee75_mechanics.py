"""Чувствительность старта на 75° к одной ошибке модели за запуск."""
import csv
from dataclasses import replace
from functools import lru_cache
from itertools import product
from multiprocessing import get_context

from knee75_run import OUT, SEEDS, PACKS, Locked, gains, body, model, metrics, mix, simulate, R, np

ROOT = OUT/'mechanics'
GRID = dict(nominal=(0,), dx_mm=(-10,-5,-3,-2,2,3,5,10),
            inertia_pct=(-25,-10,10,25), radius_pct=(-10,-5,-3,-2,-1,1,2,3,5,10),
            gap_deg=(0,.125,.5,1), cap_Nm=(.096,.15,.175,.2))
HEADER = ('pack factor value angle seed result end_s tail_deg tail_m tail_mps sat_fraction '
          'peak_deg peak_m peak_mps peak_Nm command_peak_Nm command_sat_ticks '
          'sat_ms longest_sat_ms eq_deg').split()


def jobs():
    for factor, values in GRID.items():
        for pack, val, angle, seed in product(PACKS, values, (0,5,-5), SEEDS):
            yield pack, factor, val, angle, seed


@lru_cache(None)
def config(pack, factor, value):
    b = body(pack)
    x = b.x + (value/1000 if factor=='dx_mm' else 0)
    inertia = b.inertia * (1+value/100 if factor=='inertia_pct' else 1)
    radius = R * (1+value/100 if factor=='radius_pct' else 1)
    case = replace(mix, gap_deg=value) if factor=='gap_deg' else mix
    cap = value if factor=='cap_Nm' else .3
    return (model(b.total,b.z,offset=x,inertia=inertia), case, cap, radius,
            -np.degrees(np.arctan2(x,b.z)))


def trial(job):
    pack, factor, value, angle, seed = job
    m, case, cap, radius, eq = config(pack, factor, value)
    loop = Locked(pack,0,'raw','new')
    tr = simulate(m, gains(pack)[14], case, seed, cap, angle=angle, controller=loop, radius=radius)
    cmd = np.abs(loop.commands)
    assert loop.local.used == 0 and np.isfinite(tr).all()
    assert cmd.max() <= cap and abs(tr[:,4]).max() <= cap
    sat = cmd >= cap
    changes = np.flatnonzero(np.diff(np.r_[False,sat,False]))
    longest = max(changes[1::2]-changes[::2], default=0)
    count = np.count_nonzero(sat)
    return [*job, *metrics(tr), *abs(tr[:,[2,1,3,4]]).max(axis=0),
            cmd.max(), count, count*5, longest*5, eq]


if __name__ == '__main__':
    ROOT.mkdir(exist_ok=True)
    with get_context('spawn').Pool(7) as pool, (ROOT/'runs.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(HEADER)
        out.writerows(pool.imap(trial,jobs(),chunksize=4))
