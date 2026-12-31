"""Проверка расчёта момента, неизменности предыстории и исходных журналов."""
import csv
import math
from collections import defaultdict
from statistics import median
from balance import mj
from release_limit import jobs as limit_jobs, trial as limit_trial
from release import (ROOT, OUT, HEADER, FIELDS, PACKS, SEEDS, CAP, AFTER, R, cases,
                     validation, neutral, body, plant, np, describe, run)


def acceleration():
    for pack in PACKS:
        b = body(pack)
        m = plant(pack, 'nominal')
        d = mj.MjData(m)
        for deg in (-20, -14, -10, 0, 10, 14, 20):
            for w in (-1., 0., .3):
                d.qpos[1], d.qvel[1] = math.radians(deg), w
                u = neutral(b, d.qpos[1], w)
                for delta in (-.001, 0., .001):
                    d.qfrc_applied[:] = (2*(u+delta)/R, -2*(u+delta))
                    mj.mj_forward(m, d)
                    assert d.qacc[1]*delta < 0 if delta else abs(d.qacc[1]) < 1e-10


def load():
    with (OUT/'runs.csv').open() as f:
        ref = {(r['pack'],int(r['level']),int(r['seed']),r['gains']):r for r in csv.DictReader(f)
               if r['variant']=='nominal' and r['event']=='pressure_N' and r['imu_ms']=='0'}
    assert len(ref)==80
    log = {}
    for filename, jobs in [('experiments',cases), ('validation',validation)]:
        with (ROOT/(filename+'.csv')).open() as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            assert reader.fieldnames == HEADER
        expected = list(jobs())
        assert len(rows)==len(expected)
        for job, row in zip(expected, rows):
            assert list(map(str,job)) == list(row.values())[:5] and job not in log
            log[job] = row
            pack, force, seed, mode, duration = job
            if mode in ('base','old') and seed in SEEDS and duration == 2000:
                prev = ref.pop((pack,force,seed,'new' if mode=='base' else 'old'))
                assert all(row[field]==prev[field] for field in HEADER[5:11]+HEADER[-2:]),job
            if mode in AFTER or mode.startswith('ramp'):
                base = log[pack,force,seed,'base',duration]
                assert all(row[field]==base[field] for field in HEADER[11:17]),job
    assert not ref
    return log


def reports(log):
    groups = defaultdict(list)
    for (pack,force,seed,mode,duration), row in log.items():
        groups[pack,3600 if seed in SEEDS else 3800,duration,mode].append(row)
    with (ROOT/'summary.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['pack','first_seed','duration_ms','mode','runs','pass','cutoff',
                      'before_release', *['median_'+f for f in HEADER[11:25]]])
        for key, rows in sorted(groups.items()):
            def middle(field):
                vals = [float(r[field]) for r in rows if math.isfinite(float(r[field]))]
                return median(vals) if vals else np.nan
            out.writerow([*key,len(rows),sum(r['result']=='pass' for r in rows),
                          sum(r['result']=='cutoff' for r in rows),
                          sum(math.isnan(float(r['release_deg'])) for r in rows),
                          *map(middle, HEADER[11:25])])


def replay(log):
    with (ROOT/'traces.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['pack','seed','mode',*FIELDS])
        for pack in PACKS:
            for seed in (3600,3601):
                for mode in ('base',*AFTER):
                    job = pack,4,seed,mode,2000
                    tr, loop = run(job)
                    if mode=='base':
                        reference = tr[:600].copy()
                    np.testing.assert_array_equal(reference, tr[:600])
                    assert list(map(str,describe(job,tr,loop))) == list(log[job].values())
                    if mode == 'base':
                        out.writerows([pack,seed,mode,*row] for row in loop.samples)
    for mode in ('base', 'no_dead', 'instant', 'ramp50', 'ramp100', 'ramp200'):
        job = 'Tattu',-4,3800,mode,2000
        tr, loop = run(job)
        assert list(map(str, describe(job,tr,loop))) == list(log[job].values())
        if mode=='base':
            reference = tr[:600].copy()
        np.testing.assert_array_equal(reference, tr[:600])


def limit_report(log):
    with (ROOT/'limit.csv').open() as f:
        rows = list(csv.DictReader(f))
    jobs = list(limit_jobs())
    assert len(rows)==len(set(jobs))==len(jobs)==760
    groups = defaultdict(list)
    for i, (job, row) in enumerate(zip(jobs,rows)):
        pack, duration, seed, force, mode = job
        assert list(map(str,job)) == list(row.values())[:5]
        if mode=='base':
            base = log[pack,force,seed,'base',duration]
            assert all(row[field]==base[field] for field in HEADER[5:11]+HEADER[-2:])
        if i%53 == 0:
            assert list(map(str,limit_trial(job))) == list(row.values())
        groups[pack, 3600 if seed in SEEDS else 3800, duration, mode].append(row)
    with (ROOT/'limit_summary.csv').open('w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(('pack first_seed duration_ms mode runs pass cutoff median_abs_deg '
                      'median_peak_m max_peak_m max_peak_mps').split())
        for key, group in sorted(groups.items()):
            out.writerow([*key,len(group),sum(r['result']=='pass' for r in group),
                          sum(r['result']=='cutoff' for r in group),
                          median(float(r['release_abs_deg']) for r in group),
                          median(float(r['peak_m']) for r in group),
                          max(float(r['peak_m']) for r in group),
                          max(float(r['peak_mps']) for r in group)])


if __name__ == '__main__':
    acceleration()
    data = load()
    reports(data)
    replay(data)
    limit_report(data)
    print('Проверено', len(data)+len(list(limit_jobs())), 'запусков и 80 строк основного журнала')
