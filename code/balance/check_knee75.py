"""Проверка геометрии, линеаризации, баланса сил и журнала без оборудования."""
import csv
import cmath
import math
from collections import defaultdict
from balance import mj, R
from knee75 import pose, D, R_MM, geometry
from knee75_run import (Locked, OUT, PACKS, VARIANTS, body, jobs, HEADER,
                        plant, model, gains, np, trial)


def mechanical():
    assert R*1000 == R_MM
    for theta in (74,75,76):
        b,c,w = pose(theta)
        np.testing.assert_allclose([abs(b),abs(c-D),abs(c-b),abs(w-b)], [165,165,38,165.45])
        assert abs(math.degrees(cmath.phase((w-b)/(-b)))-theta) < 1e-9
        assert b.real > 0 and b.imag < c.imag < 0 and w.imag < b.imag
        assert len(geometry(theta)) == 98
    for pack in PACKS:
        for name, changes in VARIANTS.items():
            b = body(pack, **changes)
            m = plant(pack, name)
            assert abs(sum(m.body_mass)-b.total) < 1e-10
            d = mj.MjData(m)
            d.qpos[1] = math.radians(b.pitch)
            mj.mj_forward(m, d)
            np.testing.assert_allclose(d.qacc, 0, atol=1e-11)
        b = body(pack)
        pred = Locked(pack, 2, 'dual', 'new').forecast
        m = model(b.total, b.h, inertia=b.inertia)
        for p,u,f in ((1e-6,0.,0.),(0.,.1,0.),(0.,0.,4.)):
            d = mj.MjData(m)
            d.qpos[1] = p
            d.qfrc_applied[:] = (2*u/R, -2*u)
            d.xfrc_applied[2,0] = f
            mj.mj_forward(m, d)
            np.testing.assert_allclose(d.qacc, [pred.av*p+pred.bv*u+pred.fv*f,
                                                pred.aw*p+pred.bw*u+pred.fw*f], rtol=1e-9)


def read_runs():
    with (OUT/'runs.csv').open() as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == HEADER
        rows = list(reader)
    expected = list(jobs())
    assert len(rows) == len(set(expected)) == len(expected)
    groups = defaultdict(list)
    for job, row in zip(expected, rows):
        assert tuple(str(x) for x in job) == tuple(row[k] for k in HEADER[:9])
        assert max(float(row[f]) for f in ('peak_Nm','command_peak_Nm')) <= job[5]
        assert (row['result']=='cutoff') == (float(row['peak_deg'])>=30)
        success = (float(row['end_s'])==30 and float(row['peak_deg'])<30 and
                   float(row['tail_deg'])<=1 and float(row['tail_m'])<=.1 and float(row['tail_mps'])<=.05)
        assert success == (row['result']=='pass')
        groups[job[:-2]+(abs(job[-2]),)].append(row)
    return groups


def reports(groups):
    with (OUT/'summary.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(HEADER[:7]+['abs_level','runs','pass','cutoff','pass_relative',
                                'worst_abs_speed_mps','worst_abs_angle_deg','max_command_sat_ticks'])
        for key, rows in groups.items():
            relative = sum(r['result']!='cutoff' and float(r['tail_eq_deg'])<=1
                           and float(r['tail_m'])<=.1 and float(r['tail_mps'])<=.05 for r in rows)
            out.writerow([*key, len(rows), sum(r['result']=='pass' for r in rows),
                          sum(r['result']=='cutoff' for r in rows), relative,
                          *(max(float(r[k]) for r in rows) for k in ('peak_mps','peak_deg','command_sat_ticks'))])
    with (OUT/'bodies.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow('pack variant total_kg axis_A_mm x_mm z_mm inertia_C_kgm2 inertia_W_kgm2 eq_deg'.split())
        for pack in PACKS:
            for name, changes in VARIANTS.items():
                b = body(pack, **changes)
                w = pose(changes.get('knee',75.))[2]
                out.writerow([pack, name, b.total, R_MM-w.imag, b.x*1000, b.z*1000, b.inertia,
                              b.inertia+(b.total-.9)*b.h**2, b.pitch])
    with (OUT/'gains.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow('pack position_weight kx kp kv kw'.split())
        for pack in PACKS:
            for weight, k in gains(pack).items():
                out.writerow([pack,weight,*k])


if __name__ == '__main__':
    mechanical()
    groups = read_runs()
    check = list(jobs())[::101]
    with (OUT/'runs.csv').open() as f:
        expected = list(csv.reader(f))[1::101]
    for job, row in zip(check,expected):
        assert list(map(str,trial(job))) == row, job
    reports(groups)
    print('Проверено', sum(map(len,groups.values())), 'повторено', len(check))
