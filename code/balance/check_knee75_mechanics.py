"""Проверка парных стартов, преобразования радиуса и сводки."""
import csv
from collections import defaultdict

from balance import mj, step
from knee75_mechanics import ROOT, OUT, GRID, HEADER, config, jobs, trial, simulate, np, R, gains


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def radius_test():
    for pct in GRID['radius_pct']:
        m, case, cap, radius, _ = config('Tattu','radius_pct',pct)
        d = mj.MjData(m)
        step(m,d,.1,radius=radius)
        np.testing.assert_allclose(d.qfrc_applied,[.2/radius,-.2])
        inputs = []
        def record(x,p,v,w,cap):
            inputs.append((x,v))
            return .05
        tr = simulate(m,gains('Tattu')[14],case,3600,cap,angle=0,controller=record,radius=radius)
        np.testing.assert_allclose(inputs[1:],tr[:-1,[1,3]]/(1+pct/100))


def check():
    radius_test()
    rows = read(ROOT/'runs.csv')
    keys = list(jobs())
    assert len(rows)==len(keys)==len(set(keys))==1860
    ref = {(r['pack'],float(r['cap_Nm']),int(r['level']),int(r['seed'])):r
           for r in read(OUT/'runs.csv') if r['event']=='start_deg' and r['variant']=='nominal'
           and r['imu_ms']=='0' and r['gains']=='new' and abs(int(r['level'])) in (0,5)
           and float(r['cap_Nm']) in (.096,.15,.2,.3)}
    assert len(ref)==240
    groups = defaultdict(list)
    for i,(job,r) in enumerate(zip(keys,rows)):
        pack,factor,value,angle,seed = job
        assert list(r)==HEADER and list(r.values())[:5]==list(map(str,job))
        cap = value if factor=='cap_Nm' else .3
        assert max(float(r[f]) for f in ('command_peak_Nm','peak_Nm')) <= cap
        assert 0 <= int(r['longest_sat_ms']) <= int(r['sat_ms']) == int(r['command_sat_ticks'])*5
        assert (r['result']=='cutoff') == (float(r['peak_deg'])>=30)
        passed = (float(r['end_s'])==30 and float(r['tail_deg'])<=1 and
                  float(r['tail_m'])<=.1 and float(r['tail_mps'])<=.05)
        assert passed == (r['result']=='pass')
        if factor in ('nominal','cap_Nm') and cap != .175:
            base = ref.pop((pack,cap,angle,seed))
            assert all(base[k]==r[k] for k in HEADER[5:17]), job
        if i%89==0:
            assert list(map(str,trial(job))) == list(r.values())
        groups[pack,factor,value,abs(angle)].append(r)
    assert not ref
    with (ROOT/'summary.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        fields = 'peak_deg peak_m peak_mps sat_ms longest_sat_ms'.split()
        out.writerow(['pack','factor','value','abs_start_deg','runs','pass','cutoff','eq_deg',*fields])
        for key,g in sorted(groups.items()):
            out.writerow([*key,len(g),sum(r['result']=='pass' for r in g),
                          sum(r['result']=='cutoff' for r in g),g[0]['eq_deg'],
                          *(max(float(r[k]) for r in g) for k in fields)])


if __name__ == '__main__':
    check()
    print('Проверено 1860 запусков, включая 240 совпадений с базой 75°')
