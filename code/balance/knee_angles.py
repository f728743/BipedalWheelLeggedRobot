"""Сравнение смены фиксатора и перенастройки при одинаковых возмущениях."""
import csv
from itertools import product
from multiprocessing import get_context
from knee75 import pose, R_MM, body
from knee75_run import OUT, PACKS, SEEDS, HEADER, trial

ANGLES = (65,70,75,80,85)
CASES = (('rest', 0, .3), ('start_deg', 5, .2), ('push_N', 20, .3), ('pressure_N', 4, .3))


def cases():
    for pack, knee in product(PACKS, ANGLES):
        for version in ('new', 'matched'):
            if version == 'matched' and knee == 75:
                continue
            for event, level, cap in CASES:
                for sign, seed in product((1,-1) if level else (1,), SEEDS):
                    yield pack, knee, version, 'raw', 0, cap, event, sign*level, seed


def simulate():
    with get_context('spawn').Pool(7) as pool, (OUT/'angles.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow([HEADER[0], 'knee_deg', *HEADER[2:]])
        for i, row in enumerate(pool.imap(trial, cases(), chunksize=4), 1):
            out.writerow(row)
            if i % 140 == 0:
                f.flush()
                print(i, flush=True)


def summarize():
    with (OUT/'runs.csv').open() as f:
        baseline = {tuple(r[:9]):r[9:] for r in list(csv.reader(f))[1:]}
    with (OUT/'angles.csv').open() as f:
        data = list(csv.DictReader(f))
    jobs = list(cases())
    assert len(data) == len(set(jobs)) == len(jobs) == 1260
    groups = {}
    verified = 0
    for job, row in zip(jobs, data):
        values = list(row.values())
        assert values[:9] == list(map(str, job))
        if job[1] == 75:
            ref = (values[0], 'nominal', *values[2:9])
            assert baseline[ref] == values[9:], job
            verified += 1
        assert float(row['command_peak_Nm']) <= job[5]
        assert float(row['peak_Nm']) <= job[5]
        ok = (float(row['end_s']) == 30 and float(row['peak_deg']) < 30 and float(row['tail_deg']) <= 1
              and float(row['tail_m']) <= .1 and float(row['tail_mps']) <= .05)
        assert ok == (row['result']=='pass')
        groups.setdefault(job[:3], []).append(row)
    assert verified == 140
    with (OUT/'angle_summary.csv').open('w', newline='') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(('pack knee_deg tuned_deg height_mm eq_deg pass_rest pass_start pass_push '
                      'pass_pressure cutoff max_start_m max_start_mps relative_rest relative_start relative_push relative_pressure').split())
        for (pack, knee, version), rows in groups.items():
            n = [sum(r['event']==event and r['result']=='pass' for r in rows) for event,_,_ in CASES]
            relative = [sum(r['event']==event and r['result']!='cutoff' and float(r['tail_eq_deg'])<=1
                            and float(r['tail_m'])<=.1 and float(r['tail_mps'])<=.05 for r in rows)
                        for event,_,_ in CASES]
            starts = [r for r in rows if r['event']=='start_deg']
            out.writerow([pack, knee, 75 if version=='new' else knee, R_MM-pose(knee)[2].imag,
                          body(pack,knee=knee).pitch, *n, sum(r['result']=='cutoff' for r in rows),
                          max(float(r['peak_m']) for r in starts), max(float(r['peak_mps']) for r in starts), *relative])


if __name__ == '__main__':
    simulate()
    summarize()
