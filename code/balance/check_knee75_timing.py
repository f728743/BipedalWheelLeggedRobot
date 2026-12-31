"""Проверка канала, пар с базой 75° и сводка испытаний."""
import csv
from collections import defaultdict

from knee75_timing import (Channel, CASES, OUT, ROOT, CAP, HEADER, jobs, run,
                           trial, np)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def channel_test():
    for name in CASES:
        ch = Channel(name, 3600, 10)
        arrived = set()
        for n in range(100):
            delay = ch.delay if ch.delays is None else int(ch.delays[n])
            if not 10 <= n+delay < 10+ch.loss:
                arrived.add((n+delay, n))
            ch.append((n, -n))
            latest = max((i for t,i in arrived if t <= n and
                          (not ch.buffer or n-i >= 3)), default=0)
            assert ch[0] == (latest, -latest)
        if ch.loss:
            assert ch.max_age == 2+ch.loss and ch.skipped == ch.loss
        if name == 'jitter':
            assert ch.skipped and ch.repeats and ch.max_age == 3


def references():
    ref = {}
    for r in read(OUT/'runs.csv'):
        if (r['variant'] != 'nominal' or r['gains'] != 'new' or r['cap_Nm'] != '0.3'
                or r['mode'] != ('dual' if int(r['imu_ms']) else 'raw')):
            continue
        level = int(r['level'])
        if r['event'] == ('start_deg' if level else 'rest') and abs(level) in (0,5):
            ref[r['pack'],'start',level,int(r['seed']),int(r['imu_ms'])] = r
    for r in read(OUT/'release/return/runs.csv'):
        if r['duration_ms']=='2000' and 3600 <= int(r['seed']) < 3610:
            ref[r['pack'],'force',int(r['pressure_N']),int(r['seed']),int(r['imu_ms'])] = r
    return ref


def check():
    channel_test()
    keys = list(jobs())
    rows = read(ROOT/'runs.csv')
    assert len(set(keys)) == len(keys) == len(rows) == 1480
    ref = references()
    assert len(ref) == 300
    groups = defaultdict(list)
    by_key = dict(zip(keys,rows))
    for j,(key,r) in enumerate(by_key.items()):
        pack,event,level,seed,case = key
        assert list(r) == HEADER and list(r.values())[:5] == list(map(str,key))
        assert float(r['peak_Nm']) <= CAP and float(r['command_peak_Nm']) <= CAP
        assert (r['result']=='cutoff') == (float(r['peak_deg'])>=30)
        passed = (float(r['end_s'])==30 and float(r['tail_deg'])<=1 and
                  float(r['tail_m'])<=.1 and float(r['tail_mps'])<=.05)
        assert passed == (r['result']=='pass')
        if case in ('now','d5','d10'):
            base = ref.pop((pack,event,level,seed,CASES[case][0]*5))
            for field in HEADER[5:17]:
                alias = dict(command_peak_Nm='command_Nm',command_sat_ticks='saturated_ticks')
                assert r[field] == base[alias.get(field,field) if event=='force' else field], (key,field)
        if case=='buffer':
            other = by_key[(*key[:4],'d15')]
            assert all(r[k]==other[k] for k in HEADER[5:])
        if case=='stop':
            assert int(r['stop_tick']) == (10 if event=='start' else 600)
            assert int(r['nonzero_after_stop']) <= 3
        else:
            assert r['stop_tick']=='-1'
        if event=='repeat':
            assert r['second_active']=='1'
        if j%97 == 0:
            assert list(map(str,trial(key))) == list(r.values())
        groups[pack,event if level else 'rest',case].append(r)
    assert not ref
    for pack in ('Tattu','Molicel'):
        base = run((pack,'force',4,3600,'d10'))[0]
        for case in ('same','opposite'):
            tr = run((pack,'repeat',4,3600,case))[0]
            np.testing.assert_array_equal(base[:700],tr[:700])
            assert base[700,3] != tr[700,3]
    with (ROOT/'summary.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack event case runs pass cutoff max_deg max_m max_mps max_sat_ms max_age_ms'.split())
        for key,g in sorted(groups.items()):
            def peak(field):
                return max(float(r[field]) for r in g)
            out.writerow([*key,len(g),sum(r['result']=='pass' for r in g),
                          sum(r['result']=='cutoff' for r in g),peak('peak_deg'),peak('peak_m'),
                          peak('peak_mps'),5*int(peak('command_sat_ticks')),int(peak('max_age_ms'))])


if __name__ == '__main__':
    check()
    print('Проверено 1480 запусков, включая 300 совпадений с исходными журналами')
