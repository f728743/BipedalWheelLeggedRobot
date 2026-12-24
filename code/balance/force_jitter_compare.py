"""Сводка с проверкой пар и постоянной задержки по полным журналам."""
import csv
from collections import defaultdict
from reserve_compare import passed,read
import numpy as np


def compare():
    with open('force_jitter.csv') as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==274*9
    groups = defaultdict(list)
    pairs = defaultdict(dict)
    for r in rows:
        k = tuple(list(r.values())[:6])
        d,v = int(r['spread_ticks']),r['version']
        assert (d,v) not in pairs[k]
        pairs[k][d,v] = r
        for group in ('all',k[0],k[0]+' '+k[3]+' '+k[4]):
            groups[group,d,v].append(r)
    old,new = read('encoder_observer.csv'),read('force_encoder.csv')
    assert len(pairs)==274
    for (group,p,c,e,z,s),trials in pairs.items():
        assert len(trials)==9
        assert list(trials[0,'fixed'].values())[8:]==list(trials[0,'stamp'].values())[8:]
        if group=='lost':
            for version,log in [('observer',old),('stamp',new)]:
                ref = log[p,float(c),e,float(z),int(s)]
                r = trials[0,version]
                assert (r['relative']=='pass')==passed(ref)
                assert all(r[field]==ref[field] for field in ('tail_m','tail_mps','error_deg'))
    with open('force_jitter_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('group min_ms max_ms version trials relative cutoff mean_rmse_mps max_age_ms repeated dropped local_ticks'.split())
        for (g,d,v),data in groups.items():
            row = [g,10-5*d,10+5*d,v,len(data),*(sum(r['relative']==flag for r in data) for flag in ('pass','cutoff')),
                   np.mean([float(r['rmse_mps']) for r in data]),5*max(int(r['max_age_ticks']) for r in data),
                   *(sum(int(r[field]) for r in data) for field in ('repeated','dropped','local_ticks'))]
            out.writerow(row)
            if g in ('all','lost','static','dynamic'):
                print(*row[:8])


if __name__=='__main__':
    compare()
