"""Проверка оценок, исходных журналов, пар и чувствительности к положению."""
import csv
from itertools import product
from math import isclose, isnan, sqrt
from check_speed_errors import check_sensor, read, validate, key
from speed_errors import cases, profiles, previous, probe, header
from velocity import VelocityFilter, Velocity, Settle, DT


def check_filter():
    # При точном канале и постоянном ускорении выполняется правило трапеций.
    f = VelocityFilter()
    for i in range(50):
        t = i*DT
        assert f.update(t*t,2*t)==2*t and not f.hold
    # Канал задержан на два такта. С третьего измерения доступны две
    # полные разности положения, предиктор точно восстанавливает 2t.
    f = VelocityFilter()
    for i in range(50):
        t = i*DT
        raw = 2*max(0,t-2*DT)
        v = f.update(t*t,raw)
        if i>=2:
            assert isclose(v,.95*2*t+.05*raw,abs_tol=1e-12)
    f = VelocityFilter()
    assert f.update(0,.1)==0
    f.update(0,0.)
    assert f.hold==9
    for _ in range(9):
        f.update(0,0.)
    assert f.hold==0


def index(rows,grid,versions):
    log = {(key(r),(r['kind'],float(r['level'])),r['version']):r for r in rows}
    assert len(log)==len(rows) and set(log)==set(product(cases(),grid,versions))
    for r in rows:
        validate(r)
    return log


def history():
    rows = read('velocity_validation.csv')
    old = {key(r):r for r in read('settle_validation.csv')}
    assert len(rows)==len(old)==380 and set(map(key,rows))==set(previous())
    for r in rows:
        validate(r)
        assert all(r[f]==old[key(r)][f] for f in header if f!='version')


def compare():
    log = index(read('velocity_errors.csv'),profiles,('Settle','Velocity'))
    old = [r for r in read('speed_errors.csv') if r['version']=='Settle']
    assert len(old)==1560
    for r in old:
        row = log[key(r),(r['kind'],float(r['level'])),'Settle']
        assert all(r[f]==row[f] for f in header)
    # Повтор через сам класс регулятора, без обёртки для учёта RMSE.
    for profile in profiles:
        k = next(cases())
        r = log[k,profile,'Velocity']
        again = probe((k,profile,Velocity))
        assert again[8]==r['relative']
        for field,y in zip(header[9:],again[9:]):
            x = float(r[field])
            assert x==y or (isnan(x) and isnan(y))
    mean = index(read('velocity_delay.csv'),profiles[-2:],('Mean',))
    grid = [('position_m',step) for step in (.00001,.00005,.0001)]
    log.update(index(read('velocity_limits.csv'),grid,('Settle','Velocity')))
    with open('velocity_errors_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('kind level group pairs old_pass new_pass gained lost old_cut new_cut raw_rmse estimate_rmse mean_rmse mean_pass'.split())
        for profile in [*profiles,*grid]:
            for group in ['all',*dict.fromkeys(k[1:4] for k in cases())]:
                keys = [k for k in cases() if group=='all' or k[1:4]==group]
                a,b = [[log[k,profile,version] for k in keys] for version in ('Settle','Velocity')]
                def count(rows,result):
                    return sum(r['relative']==result for r in rows)
                def rmse(rows,field):
                    return sqrt(sum(float(r[field])**2*int(r['steps']) for r in rows)
                                /sum(int(r['steps']) for r in rows))
                flags = [(x['relative']=='pass',y['relative']=='pass') for x,y in zip(a,b)]
                row = [*profile,group if group=='all' else ' '.join(map(str,group)),len(keys),
                       count(a,'pass'),count(b,'pass'),sum(y and not x for x,y in flags),
                       sum(x and not y for x,y in flags),count(a,'cutoff'),count(b,'cutoff')]
                if profile not in grid:
                    row.extend([rmse(b,'raw_rmse'),rmse(b,'estimate_rmse')])
                if profile[0]=='delay_ms':
                    control = [mean[k,profile,'Mean'] for k in keys]
                    row.extend([rmse(control,'estimate_rmse'),count(control,'pass')])
                out.writerow(row+['']*(14-len(row)))
                if group=='all':
                    print(*row)


if __name__ == '__main__':
    check_sensor()
    check_filter()
    history()
    compare()
