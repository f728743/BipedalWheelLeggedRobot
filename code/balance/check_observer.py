"""Проверка времени пакета, прогноза и полноты испытаний."""
import csv
from math import isclose, sqrt
from itertools import product
from check_speed_errors import key, read, validate, check_sensor
from observer_runs import cases, profiles, previous, steps, ages, limits, speed_header
from encoder import Observer, Velocity, Packet, DT


def check_model():
    # Накопление угла не должно менять переключатель интегратора LQR.
    for step in (0.,.0001):
        ctrl = Observer('Molicel',step)
        for i in range(80):
            ctrl(.01,.001,0.,0.,.4)
            assert ctrl.integral is True
        assert ctrl.bias != 0.
    for p in ('Tattu','Molicel'):
        base,ctrl = Velocity(p),Observer(p)
        for i in range(200):
            state = (i*.0001,.001,.02,.005,.4)
            assert base(*state)==ctrl(*state)
    # Подмена избыточной разностной скорости не должна менять оценку.
    a,b = Observer('Tattu',.0001,2),Observer('Tattu',.0001,2)
    for i in range(100):
        x = i*.0002
        assert a(x,.01,123.,.02,.4)==b(x,.01,-123.,.02,.4)
        assert a.x_hat==b.x_hat and a.v_hat==b.v_hat

    for age in ages:
        # Постоянная скорость после начального заполнения.
        ctrl = Observer('Tattu',.0001,age)
        for i in range(20):
            x,v = ctrl.estimate(.2*DT*max(0,i-age),0.,999.,0.)
            if i>=age+1:
                assert isclose(v,.2) and isclose(x,.2*DT*i)
        # Постоянное ускорение с точно известной поправкой.
        ctrl = Observer('Tattu',.0001,age)
        ctrl.request = -.3*ctrl.cv
        for i in range(20):
            x,v = ctrl.estimate(.15*(DT*max(0,i-age))**2,0.,0.,0.)
            if i>=age+1:
                assert isclose(v,.3*DT*i) and isclose(x,.15*(DT*i)**2)
    # Оба поля получены из одного отсчёта и задержаны на два шага.
    packet = Packet('Tattu',.0001,2,Observer)
    inputs = []
    def record(x,p,v,w):
        inputs.append((x,v))
        return 0.,0.
    packet.ctrl.estimate = record
    for x in (0.,.00012,.00031,.00031,.0004):
        packet(x,0.,123.,0.,.4)
    assert len(inputs)==5
    for (x,v),(a,b) in zip(inputs,[(0,0),(0,0),(0,0),(.0001,.02),(.0003,.04)]):
        assert isclose(x,a) and isclose(v,b)


def identical(r,b):
    validate(r)
    for field in speed_header[8:]:
        assert r[field]==b[field],(key(r),field)


def history():
    rows = read('observer_validation.csv')
    base = {key(r):r for r in read('velocity_validation.csv')}
    assert len(rows)==len(base)==380 and set(map(key,rows))==set(previous())
    for r in rows:
        identical(r,base[key(r)])
    def profile_key(r):
        return key(r),(r['kind'],float(r['level']))
    old = {profile_key(r):r for r in read('velocity_errors.csv') if r['version']=='Velocity'}
    rows = read('observer_errors.csv')
    new = {profile_key(r):r for r in rows}
    assert len(rows)==len(old)==len(new)==1560 and new.keys()==old.keys()==set(product(cases(),profiles))
    with open('observer_errors_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('kind level trials old_pass new_pass old_cut new_cut'.split())
        for profile in profiles:
            group = [(old[k,profile],new[k,profile]) for k in cases()]
            for a,b in group:
                identical(b,a)
            out.writerow([*profile,len(group),*[sum(r['relative']==result for r in version)
                           for result in ('pass','cutoff') for version in zip(*group)]])


def summarize(a,b):
    def rmse(rows,field):
        return sqrt(sum(float(r[field])**2*int(r['steps']) for r in rows)
                    /sum(int(r['steps']) for r in rows))
    counts = []
    for result in ('pass','cutoff'):
        flags = [(x['relative']==result,y['relative']==result) for x,y in zip(a,b)]
        counts.extend([sum(x for x,y in flags),sum(y for x,y in flags),
                       sum(y and not x for x,y in flags),sum(x and not y for x,y in flags)])
    return [len(a),*counts,rmse(a,'estimate_rmse'),rmse(b,'estimate_rmse'),rmse(b,'raw_rmse')]


def compare_encoder():
    prior = {(key(r),float(r['level'])):r for r in read('velocity_limits.csv') if r['version']=='Velocity'}
    with open('observer_joint_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('mode step_m delay_ms group pairs old_pass new_pass gained lost old_cut new_cut added avoided old_rmse new_rmse raw_rmse'.split())
        for name,qs,delays in [('joint',steps,ages),('limits',limits,(2,))]:
            rows = read('observer_'+name+'.csv')
            log = {(key(r),float(r['step_m']),int(r['age_ticks']),r['version']):r for r in rows}
            versions = ('Velocity','Observer')
            assert len(rows)==len(log) and set(log)==set(product(cases(),qs,delays,versions))
            for r in rows:
                validate(r)
                assert 0<int(r['steps'])<=6000
                if name=='limits' and r['version']=='Velocity':
                    identical(r,prior[key(r),float(r['step_m'])])
            for q,d in product(qs,delays):
                for tag in ['all',*dict.fromkeys(k[1:4] for k in cases())]:
                    keys = [k for k in cases() if tag=='all' or tag==k[1:4]]
                    pair = [[log[k,q,d,v] for k in keys] for v in versions]
                    row = [name,q,round(d*DT*1000),tag if tag=='all' else ' '.join(map(str,tag)),*summarize(*pair)]
                    out.writerow(row)
                    if tag=='all':
                        print(*row)


def check_age():
    rows = read('observer_age.csv')
    grid = {(key(r),int(r['assumed_ticks'])):r for r in rows}
    assert len(rows)==len(grid)==600 and set(grid)==set(product(cases(),range(5)))
    ref = {key(r):r for r in read('observer_joint.csv') if r['version']=='Observer'
           and float(r['step_m'])==.0001 and int(r['age_ticks'])==2}
    for r in rows:
        validate(r)
        if int(r['assumed_ticks'])==2:
            assert all(ref[key(r)][f]==v for f,v in r.items() if f!='assumed_ticks')
    for d in range(5):
        g = [grid[k,d] for k in cases()]
        print('Возраст',d,'успехи',sum(r['relative']=='pass' for r in g),
              'RMSE',sqrt(sum(float(r['estimate_rmse'])**2*int(r['steps']) for r in g)
                          /sum(int(r['steps']) for r in g)))


if __name__ == '__main__':
    check_sensor()
    check_model()
    history()
    compare_encoder()
    check_age()
