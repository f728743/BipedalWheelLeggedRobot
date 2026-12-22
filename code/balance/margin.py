"""Предел команды на колесо и начальный наклон при фиксированном mix."""
import csv
from functools import lru_cache
from itertools import product
from multiprocessing import get_context
from imperfections import model, gain, simulate, metrics, mix, np

packs = {'Tattu':3.867, 'Molicel':4.512}
caps = [.096,.10,.11,.12,.15,.20,.25,.30,.35,.40,.45,.50]
angles = [3,4,5,6,8,10,12,15,18,20]


@lru_cache(None)
def system(pack):
    m = model(packs[pack], .18)
    return m, gain(m)


def trial(args):
    pack, cap, angle, seed = args
    tr = simulate(*system(pack), mix, seed, cap, angle=angle)
    return [*args,*metrics(tr),*np.max(abs(tr[:,[1,3,4]]),axis=0)]


if __name__ == '__main__':
    with open('sensitivity.csv') as f:
        baseline = {(r['pack'],int(r['seed'])):r for r in csv.DictReader(f) if r['case']=='mix'}
    with get_context('spawn').Pool(6) as pool, open('margin.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm angle_deg seed result end_s tail_deg tail_m tail_mps sat_fraction peak_m peak_mps peak_Nm'.split())
        for row in pool.imap(trial,product(packs,caps,angles,range(30)),chunksize=5):
            pack,cap,angle,seed = row[:4]
            if cap==.096 and angle==3:
                ref = baseline[pack,seed]
                assert row[4]==ref['result']
                np.testing.assert_allclose(row[5:10], [float(ref[key]) for key in
                    ('end_s','tail_deg','tail_m','tail_mps','sat_fraction')],equal_nan=True)
            out.writerow(row)
            if seed==29:
                f.flush()
