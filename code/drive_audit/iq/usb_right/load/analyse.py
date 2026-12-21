"""Offline summaries. Attribute each sample to traffic AFTER the preceding sample."""
import json
import csv
from pathlib import Path
import numpy as np
from capture import PERIOD, N, ORDER

D=Path(__file__).resolve().parent
RUN=D/'run-20261221-202117'
LEVELS=(0,16,32)


def load():
    rows=list(map(json.loads,(RUN/'samples.jsonl').read_text().splitlines()))
    assert len(rows)==len(ORDER)*3*(N+1)
    final=json.loads((RUN/'final.json').read_text())
    assert final['matched'] and final['state']==1 and not any(final['errors'])
    assert all(r['state']==1 and not any(r['errors']) for r in rows)
    return {k:np.array([r[k] for r in rows]) for k in rows[0] if k!='errors'}


def windows(a):
    for block,order in enumerate(ORDER,1):
        for extra in order:
            mask=(a['block']==block)&(a['extra']==extra)
            assert np.array_equal(a['j'][mask],np.arange(N+1))
            count=a['count'][mask][:-1]
            for p in 'bc':
                mid=(a[p+'t'][mask]+a[p+'end'][mask])/2
                dt=1000*np.diff(mid)
                v=a['i'+p][mask][1:]
                z=(a[p+'0'][mask][1:]+a[p+'1'][mask][1:])/2
                dev=abs(v-np.median(v))
                clean=(abs(dt-PERIOD*1000)<1)&(count==extra)
                yield dict(block=block,extra=extra,phase=p,n=len(v),
                           extra_ms=np.median((a['end']-a['base_end'])[mask][:-1])*1000,
                           clean_hits=int(sum(dev[clean]>.25)),avg_extra=count.mean(),short=int(sum(count<extra)),
                           rate=N/(mid[-1]-mid[0]),jitter95=np.percentile(abs(dt-25),95),
                           max_jitter=max(abs(dt-25)),mean=v.mean(),std=v.std(),median=np.median(v),
                           clean_n=int(clean.sum()),clean_mean=v[clean].mean(),
                           late_mean=v[N//2:].mean(),offset=z.mean(),uncorrected=(v+z).mean(),
                           bus=a['vbus'][mask][1:].mean(),peak=max(dev),
                           **{f'n{k}':int(sum(dev>k/1000)) for k in (200,250,300)})


def summaries(rows):
    for p in 'bc':
        for extra in LEVELS:
            w=[r for r in rows if r['extra']==extra and r['phase']==p]
            yield dict(extra=extra,phase=p,
                       **{k:sum(r[k] for r in w) for k in ('n','short','n200','n250','n300','clean_n','clean_hits')},
                       **{k:np.mean([r[k] for r in w]) for k in ('avg_extra','extra_ms','rate','jitter95','mean','std','median','clean_mean','late_mean','offset','uncorrected','bus')},
                       max_jitter=max(r['max_jitter'] for r in w),peak=max(r['peak'] for r in w))


def differences(rows):
    for p in 'bc':
        for block in range(1,7):
            w={r['extra']:r for r in rows if r['phase']==p and r['block']==block}
            yield dict(phase=p,block=block,**{k:w[32][k]-w[0][k] for k in
                ('mean','std','median','clean_mean','late_mean','offset','uncorrected','bus')})


def save(name,rows):
    with (D/name).open('w') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k:round(v,9) if isinstance(v,float) else v for k,v in row.items()})


if __name__=='__main__':
    w=list(windows(load()))
    save('windows.csv',w)
    save('summary.csv',list(summaries(w)))
    save('paired.csv',list(differences(w)))
