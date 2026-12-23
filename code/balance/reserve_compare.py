"""Проверка всех пар, включая точное совпадение исходных метрик Early."""
import csv
from collections import defaultdict
from compare import read, stats, events, limits, packs, np
from adaptive_compare import relative
from smooth_pilot import losses
from reserve_run import run, fields
from reserve import Reserve
from early import Early


def passed(row):
    return relative(row,row['error_deg'])


def start_stats(pairs):
    a,b = zip(*pairs)
    peaks = [fn(float(r[f]) for r in rows) for f,fn in zip(fields,(max,max,min,max,min))
             for rows in (a,b)]
    changes = [sum(direction*(float(y[f])-float(x[f]))>1e-12 for x,y in pairs)
               for f in ('first_mps','first_Nm') for direction in (-1,1)]
    return [*peaks,*changes]


def compare():
    original,old,new = [read(name+'.csv') for name in ('early','reserve_base','reserve')]
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and original.keys()==old.keys()==new.keys()==expected
    groups = defaultdict(list)
    for k,row in new.items():
        p,c,e,z,s = k
        for tag in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[tag].append(k)
        assert all(old[k][f]==value for f,value in original[k].items()),k
        assert row['eq_deg']==old[k]['eq_deg']
        if passed(old[k]):
            groups['previous_pass'].append(k)
        if old[k]!=row:
            groups['changed'].append(k)
        if e=='offset_mm' and z==20 and c>=.3:
            groups['large_offset'].append(k)
        for r in (old[k],row):
            assert min(float(r['margin_Nm']),float(r['command_margin_Nm'])) >= -1e-12
            assert float(r['first_mps'])<=float(r['peak_mps'])
        if c==.3 and s==0:
            for log,ctrl in ((old,Early),(new,Reserve)):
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
    with open('reserve_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['group',*'trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost'.split(),
                      *[v+'_'+field for field in fields for v in ('old','new')],
                      'slower','faster','lower_torque','higher_torque'])
        for tag,keys in groups.items():
            pairs = [(old[k],new[k]) for k in keys]
            flags = [(passed(a),passed(b)) for a,b in pairs]
            row = [tag,*stats(pairs),sum(x for x,y in flags),sum(y for x,y in flags),
                   sum(y and not x for x,y in flags),sum(x and not y for x,y in flags),
                   *start_stats(pairs)]
            out.writerow(row)
            if tag in ('all','previous_pass','large_offset','changed'):
                print(*row)
    assert len(groups['previous_pass'])==7778
    assert all(passed(new[k]) for k in groups['previous_pass'])


if __name__ == '__main__':
    compare()
