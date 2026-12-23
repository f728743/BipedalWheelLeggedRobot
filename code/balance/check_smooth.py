"""Полнота независимой проверки и сохранение успехов прошлой серии."""
import csv
from itertools import product


def read_rows(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def key(row):
    return tuple(int(row[name]) for name in ('offset_mm','slope_deg','force_N','seed')) + (row['pack'],)


if __name__ == '__main__':
    rows = read_rows('smooth_validation.csv')
    old = {key(r):r for r in read_rows('adaptive_validation.csv') if r['version']=='Adaptive'}
    expected = set(product((2,-2),range(800,830),('Recovery','Adaptive','Smooth')))
    assert len(rows)==300 and len(old)==120
    for r in rows:
        assert float(r['end_s'])==30 and r['relative']!='cutoff'
        ok = float(r['error_deg'])<=1 and float(r['tail_m'])<=.1 and float(r['tail_mps'])<=.05
        assert ok == (r['relative']=='pass')
        if float(r['cap_Nm'])==.15:
            assert r['pack']=='Molicel' and r['offset_mm']==r['force_N']=='0'
            expected.remove((int(r['slope_deg']),int(r['seed']),r['version']))
            if r['version']=='Smooth':
                assert ok
        else:
            assert float(r['cap_Nm'])==.4 and r['version']=='Smooth'
            before = old.pop(key(r))
            assert r['relative']==before['relative']
            if int(r['force_N'])==0:
                assert all(r[k]==before[k] for k in before if k!='version')
    assert not old and not expected
