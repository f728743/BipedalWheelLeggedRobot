"""Проверка состава обеих сеток, исходов и всех полей журналов."""
import csv
from hashlib import sha256
from pathlib import Path
from compare import read, events, limits, packs
from settle_compare import summary


def compare(mode):
    files = [Path(f'{name}_{mode}.csv') for name in ('force','cpp')]
    py,cpp = map(read,files)
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and py.keys()==cpp.keys()==expected
    digests = [sha256(f.read_bytes()).hexdigest() for f in files]
    for name in ['all','link',*dict(events)]:
        keys = [k for k in py if name=='all' or k[2]==name or
                (name=='link' and k[2] in ('outage_ms','push_loss_ms'))]
        pairs = [(py[k],cpp[k]) for k in keys]
        row = [mode,name,*summary(pairs)[:13],sum(a!=b for a,b in pairs)]
        if name in ('all','link'):
            print(*row)
        yield row
    assert digests[0]==digests[1],digests


if __name__=='__main__':
    rows = [row for mode in ('exact','encoder') for row in compare(mode)]
    with open('cpp_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('mode group trials py_abs cpp_abs gained lost py_cut cpp_cut avoided added py_relative cpp_relative relative_gained relative_lost different_rows'.split())
        out.writerows(rows)
