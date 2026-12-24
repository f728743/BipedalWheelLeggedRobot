"""Общий пакет энкодера с переменной задержкой и перестановкой отсчётов."""
import csv
from itertools import product
from multiprocessing import get_context
import numpy as np
from force_run import Loop,DT
from observer import Observer
from force_pilot import losses
from reserve_compare import passed
from reserve_run import run
from functools import lru_cache
from speed_errors import cases,measure,packs


class Channel(Loop):
    def __init__(self,pack,seed,spread,version):
        super().__init__(pack,backup=version!='observer')
        if version=='observer':
            self.ctrl = Observer(pack,self.step,2)
        self.stamped = version=='stamp'
        self.delays = np.random.default_rng([seed,20261224]).integers(2-spread,3+spread,6000)
        self.pending = {}
        self.n,self.last = 0,-1
        self.local_x = self.local_v = self.error = 0.
        self.repeated = self.dropped = self.oldest = 0

    def __call__(self,x,p,v,w,cap):
        n = self.n
        pos = round(x/self.step)*self.step
        arrival = n+int(self.delays[n])
        if arrival in self.pending:
            self.dropped += 1
        self.pending[arrival] = n,pos,(pos-self.previous)/DT
        self.previous = pos
        packet = self.pending.pop(n,None)
        if packet and packet[0]>self.last:
            self.last,self.local_x,self.local_v = packet
        else:
            self.dropped += int(packet is not None)
            self.repeated += int(self.last>=0)
        age = n-self.last
        if self.last>=0:
            self.oldest = max(age,self.oldest)
        if self.stamped:
            self.ctrl.age = age
        cmd = self.ctrl(self.local_x,p,self.local_v,w,cap)
        self.error += (self.ctrl.v_hat-v)**2
        self.n += 1
        return cmd


def trial(job):
    group,k,spread,version = job
    loop = Channel(k[0],k[-1],spread,version)
    def factory(pack):
        return loop
    if group=='static':
        result,err,x,v = measure(k,factory)[:4]
    else:
        row = dict(zip(grid_header(),run(k,factory)))
        result = 'pass' if passed(row) else ('cutoff' if row['result']=='cutoff' else 'fail')
        err,x,v = row['error_deg'],row['tail_m'],row['tail_mps']
    used = loop.local.used if loop.local else 0
    assert loop.oldest<=2+spread
    if group=='static' or k[2] not in ('outage_ms','push_loss_ms'):
        assert not used
    return [group,*k,spread,version,result,err,x,v,(loop.error/loop.n)**.5,
            loop.n,loop.repeated,loop.dropped,loop.oldest,used]


@lru_cache(None)
def grid_header():
    with open('observer.csv') as f:
        return next(csv.reader(f))


if __name__=='__main__':
    events = [('pressure_N',4),('push_N',10),('outage_ms',500),('push_loss_ms',200)]
    trials = [('static',k) for k in cases()]+[('lost',k) for k in losses()]
    trials += [('dynamic',(p,.3,e,z,s)) for p,(e,z),s in product(packs,events,range(1400,1410))]
    jobs = [(g,k,d,v) for g,k in trials for d,v in product(range(3),('observer','fixed','stamp'))]
    with get_context('spawn').Pool(4) as pool, open('force_jitter.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('group pack cap_Nm event_or_mm level_or_deg seed spread_ticks version relative error_deg tail_m tail_mps rmse_mps ticks repeated dropped max_age_ticks local_ticks'.split())
        for row in pool.imap(trial,jobs,chunksize=3):
            out.writerow(row)
            if row[6:8]==[2,'stamp']:
                f.flush()
