"""Два критерия на исходной сетке и контроль исторических регрессий."""
import csv
from collections import defaultdict
from compare import read, stats, events, limits, packs, np
from adaptive_compare import relative
from smooth_pilot import losses
from smooth_run import run
from early import Early


def compare():
    old,new = read('smooth.csv'),read('early.csv')
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and old.keys()==new.keys()==expected
    groups = defaultdict(list)
    for k,row in new.items():
        p,c,e,z,s = k
        for tag in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[tag].append(k)
        assert row['eq_deg']==old[k]['eq_deg']
        if e not in ('offset_mm','slope_deg'):
            assert row==old[k], k
        if c==.4 and s==0:
            for log,values in ((old,run(k)),(new,run(k,Early))):
                assert log[k]['result']==values[5]
                np.testing.assert_allclose(list(map(float,list(log[k].values())[6:])),
                                           values[6:],equal_nan=True)
    groups['lost12'] = losses()
    with open('diagnosis.csv') as f:
        groups['push29'] = [(r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed']))
                            for r in csv.DictReader(f)]
    assert len(set(groups['push29']))==29
    assert all(new[k]['result']!='cutoff' for k in groups['push29'])
    assert all(relative(new[k],new[k]['error_deg']) for k in groups['lost12'])
    with open('early_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('group trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost changed'.split())
        for tag,keys in groups.items():
            pairs = [(old[k],new[k]) for k in keys]
            flags = [(relative(a,a['error_deg']),relative(b,b['error_deg'])) for a,b in pairs]
            row = [tag,*stats(pairs),sum(x for x,y in flags),sum(y for x,y in flags),
                   sum(y and not x for x,y in flags),sum(x and not y for x,y in flags),
                   sum(a!=b for a,b in pairs)]
            out.writerow(row)
            if tag in ('all','lost12','push29','slope_deg','offset_mm','offset_mm 20.0'):
                print(*row)


if __name__ == '__main__':
    compare()
