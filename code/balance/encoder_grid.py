"""Полная дополнительная сетка с одним задержанным энкодером вместо точных входов."""
import csv
from functools import partial
from multiprocessing import get_context
from encoder import Packet, Observer, Velocity
from reserve_run import run, read


class Shared(Packet):
    def __init__(self,pack,factory):
        super().__init__(pack,.0001,2,factory)

    @property
    def angle(self):
        return self.ctrl.angle


def controller(factory):
    return partial(Shared,factory=factory)


def pair(k):
    return run(k,controller(Velocity)),run(k,controller(Observer))


if __name__ == '__main__':
    base = read('velocity.csv')
    with get_context('spawn').Pool(7) as pool, \
            open('encoder_velocity.csv','w',newline='') as a, \
            open('encoder_observer.csv','w',newline='') as b:
        writers = [csv.writer(f,lineterminator='\n') for f in (a,b)]
        for writer in writers:
            writer.writerow(next(iter(base.values())).keys())
        for rows in pool.imap(pair,base,chunksize=4):
            for writer,row in zip(writers,rows):
                writer.writerow(row)
            if rows[0][4]==29:
                a.flush()
                b.flush()
