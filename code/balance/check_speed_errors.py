"""Проверка канала скорости, комплектности и парных исходов."""
import csv
from collections import defaultdict
from itertools import product
from math import isclose, isnan
from speed_errors import Sensor, cases, profiles, previous, probe, Reserve, Settle


def key(r):
    return r['pack'],float(r['cap_Nm']),int(r['offset_mm']),int(r['slope_deg']),int(r['seed'])


def check_sensor():
    for kind,level,expected in [('exact',0,[1,2,3]),('bias_mps',-.01,[.99,1.99,2.99]),
                                ('scale_pct',5,[1.05,2.1,3.15]),('delay_ms',5,[0,1,2]),
                                ('delay_ms',10,[0,0,1])]:
        sensor = Sensor(lambda *args:args,0,kind,level)
        for v,target in enumerate(expected,1):
            x,p,measured,w,c = sensor(.1,.2,v,.3,.4)
            assert (x,p,w,c)==(.1,.2,.3,.4) and isclose(measured,target)
    def noise(seed):
        sensor = Sensor(lambda x,p,v,w,c:v,seed,'noise_mps',.01)
        return [sensor(0,0,0,0,0) for _ in range(10)]
    assert noise(1)==noise(1) and noise(1)!=noise(2)


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def validate(row):
    assert min(float(row[k]) for k in ('margin_Nm','command_margin_Nm'))>=0
    if row['relative']!='cutoff':
        ok = float(row['error_deg'])<=1 and float(row['tail_m'])<=.1 and float(row['tail_mps'])<=.05
        assert ok==(row['relative']=='pass')


def history():
    old = {key(r):r for r in read('reserve_validation.csv') if r['version']=='Reserve'}
    rows = read('settle_validation.csv')
    new = {key(r):r for r in rows}
    assert len(new)==len(rows)==380 and old.keys()==new.keys()==set(previous())
    for k,b in new.items():
        validate(b)
        assert old[k]['relative']==b['relative']=='pass'
        if k[2]*k[3]>=0:
            assert all(old[k][f]==b[f] for f in old[k] if f!='version')
    for f in ('tail_mps','first_mps','first_Nm'):
        print(f,'lower/higher',*[sum(sign*(float(new[k][f])-float(old[k][f]))>1e-12
                                      for k in new) for sign in (-1,1)])


def compare():
    rows = read('speed_errors.csv')
    versions = ('Reserve','Settle')
    log = {(key(r),(r['kind'],float(r['level'])),r['version']):r for r in rows}
    assert len(log)==len(rows)==3120 and set(log)==set(product(cases(),profiles,versions))
    for r in rows:
        validate(r)
    for profile,factory in product(profiles,(Reserve,Settle)):
        k = next(cases())
        row = log[k,profile,factory.__name__]
        repeat = probe((k,profile,factory))
        assert row['relative']==repeat[8]
        for x,y in zip(list(row.values())[9:],repeat[9:]):
            assert float(x)==y or (isnan(float(x)) and isnan(y))
    groups = defaultdict(list)
    for k,profile in product(cases(),profiles):
        p,c,dx,slope,seed = k
        for group in ('all',p,f'{c} {dx} {slope}',f'{p} {c} {dx} {slope}'):
            groups[profile,group].append([log[k,profile,v] for v in versions])
    with open('speed_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('kind level group pairs old_pass new_pass gained lost old_cut new_cut avoided added old_speed_fail new_speed_fail'.split())
        for ((kind,level),name),pairs in groups.items():
            row = [kind,level,name,len(pairs)]
            for result in ('pass','cutoff'):
                flags = [(a['relative']==result,b['relative']==result) for a,b in pairs]
                counts = [sum(x for x,y in flags),sum(y for x,y in flags),
                          sum(y and not x for x,y in flags),sum(x and not y for x,y in flags)]
                if result=='cutoff':
                    counts[2:] = counts[2:][::-1]
                row.extend(counts)
            row.extend(sum(r['relative']=='fail' and float(r['tail_mps'])>.05 for r in group)
                       for group in zip(*pairs))
            out.writerow(row)
            if name=='all':
                print(*row)


if __name__ == '__main__':
    check_sensor()
    history()
    compare()
