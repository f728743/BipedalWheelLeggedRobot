"""Парная проверка исходных успехов, скорости в окне и пределов при старте."""
import csv
from collections import defaultdict
from compare import read, stats, events, limits, packs, np
from reserve_compare import passed, start_stats, losses, run, fields
from settle import Reserve, Settle


def summary(pairs):
    flags = [(passed(a),passed(b)) for a,b in pairs]
    speeds = [(float(a['tail_mps']),float(b['tail_mps'])) for a,b in pairs if passed(a)]
    peaks = [max((s[i] for s in speeds),default=np.nan) for i in (0,1)]
    return [*stats(pairs),sum(x for x,y in flags),sum(y for x,y in flags),
            sum(y and not x for x,y in flags),sum(x and not y for x,y in flags),
            *peaks,*[.05-v for v in peaks],sum(y<x for x,y in speeds),sum(y>x for x,y in speeds),
            *start_stats(pairs)]


def compare(old_name='reserve', new_name='settle', old_ctrl=Reserve, new_ctrl=Settle):
    old,new = read(old_name+'.csv'),read(new_name+'.csv')
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and old.keys()==new.keys()==expected
    groups = defaultdict(list)
    for k,row in new.items():
        p,c,e,z,s = k
        for tag in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[tag].append(k)
        assert row['eq_deg']==old[k]['eq_deg']
        if e=='offset_mm' and z==20 and c>=.3:
            groups['large_offset'].append(k)
        elif new_name=='settle' and row!=old[k]:
            raise AssertionError(k)
        if c==.3 and s==0:
            for log,ctrl in ((old,old_ctrl),(new,new_ctrl)):
                values = run(k,ctrl)
                assert log[k]['result']==values[5]
                np.testing.assert_allclose(list(map(float,list(log[k].values())[6:])),
                                           values[6:],equal_nan=True)
    groups['lost12'] = losses()
    with open('diagnosis.csv') as f:
        groups['push29'] = [(r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed']))
                            for r in csv.DictReader(f)]
    assert len(set(groups['push29']))==29
    assert all(new[k]['result']!='cutoff' for k in groups['push29'])
    assert all(passed(new[k]) for k in groups['lost12'])
    with open(new_name+'_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['group',*'trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost'.split(),
                      *'old_tail_mps new_tail_mps old_gap_mps new_gap_mps tail_lower tail_higher'.split(),
                      *[v+'_'+field for field in fields for v in ('old','new')],
                      'first_slower','first_faster','lower_torque','higher_torque'])
        for tag,keys in groups.items():
            row = [tag,*summary([(old[k],new[k]) for k in keys])]
            out.writerow(row)
            if tag in ('all','large_offset'):
                print(*row)
    previous = {k for k in old if passed(old[k])}
    print("Изменились поля журнала в парах",sum(old[k]!=new[k] for k in old))
    assert len(previous)==7778 and all(passed(new[k]) for k in previous)


if __name__ == '__main__':
    compare()
