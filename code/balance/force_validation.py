"""Новые seed для обрыва 200 мс с толчком при минимальном моменте."""
from itertools import product
from multiprocessing import get_context
import csv
from force_jitter import trial,packs


if __name__=='__main__':
    jobs = [('validation',(p,.096,'push_loss_ms',200,s),d,'stamp')
            for d,p,s in product(range(3),packs,range(1500,1530))]
    with open('force_jitter.csv') as f:
        header = next(csv.reader(f))
    with get_context('spawn').Pool(3) as pool, open('force_validation.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(header)
        rows = pool.map(trial,jobs)
        out.writerows(rows)
        for d in range(3):
            print(d,sum(r[8]=='pass' for r in rows if r[6]==d))
