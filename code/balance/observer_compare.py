"""Проверка одинаковых условий на эталонной и дополнительной сетках."""
from collections import defaultdict
import csv
from compare import read, events, limits, packs, np
from settle_compare import compare, summary, passed, run, losses, fields
from encoder_grid import controller, Observer, Velocity


def grid():
    baseline = read('observer.csv')
    old,new = read('encoder_velocity.csv'),read('encoder_observer.csv')
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and baseline.keys()==old.keys()==new.keys()==expected
    groups = defaultdict(list)
    for k,row in new.items():
        p,c,e,z,s = k
        for tag in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[tag].append(k)
        assert row['eq_deg']==old[k]['eq_deg']==baseline[k]['eq_deg']
        if passed(baseline[k]):
            groups['original_pass'].append(k)
        if c==.3 and s==0:
            for log,ctrl in ((old,Velocity),(new,Observer)):
                values = run(k,controller(ctrl))
                assert log[k]['result']==values[5]
                np.testing.assert_allclose(list(map(float,list(log[k].values())[6:])),
                                           values[6:],equal_nan=True)
    groups['lost12'] = losses()
    with open('diagnosis.csv') as f:
        groups['push29'] = [(r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed']))
                            for r in csv.DictReader(f)]
    with open('encoder_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['reference','group',*'trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost'.split()])
        for name,log in [('Velocity',old),('exact',baseline)]:
            for tag,keys in groups.items():
                pairs = [(log[k],new[k]) for k in keys]
                row = [name,tag,*summary(pairs)[:13]]
                out.writerow(row)
                if tag in ('all','original_pass','lost12','push29'):
                    print(*row)


if __name__ == '__main__':
    compare('velocity','observer',Velocity,Observer)
    grid()
