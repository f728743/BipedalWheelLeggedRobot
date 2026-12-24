"""Полная сетка с общей задержкой и отдельная проверка прежнего удержания."""
from functools import partial
from multiprocessing import get_context
import csv
from reserve_run import read,run
from force_run import Loop


def pair(k):
    primary = run(k,Loop)
    held = run(k,partial(Loop,backup=False)) if k[2] in ('outage_ms','push_loss_ms') else primary
    return primary,held


if __name__ == '__main__':
    base = read('encoder_observer.csv')
    with get_context('spawn').Pool(6) as pool, open('force_encoder.csv','w',newline='') as a, open('force_hold.csv','w',newline='') as b:
        writers = [csv.writer(f,lineterminator='\n') for f in (a,b)]
        for writer in writers:
            writer.writerow(next(iter(base.values())).keys())
        for rows in pool.imap(pair,base,chunksize=4):
            for writer,row in zip(writers,rows):
                writer.writerow(row)
            if rows[0][4]==29:
                a.flush()
                b.flush()
