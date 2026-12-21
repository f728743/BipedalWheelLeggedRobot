"""Offline summaries. Each block contains one window of each polling period."""
import csv
import json
from pathlib import Path
import numpy as np
from collect import COUNT, ORDER, PERIODS

FOLDER=Path(__file__).resolve().parent/'run-20261221-201823'


def read():
    rows=list(map(json.loads,(FOLDER/'samples.jsonl').read_text().splitlines()))
    assert len(rows)==len(ORDER)*len(PERIODS)*(COUNT+1)
    assert all(r['state']==1 and not any(r['errors']) for r in rows)
    last=json.loads((FOLDER/'final.json').read_text())
    assert last['matched'] and last['state']==1 and not any(last['errors'])
    return {k:np.array([r[k] for r in rows]) for k in rows[0] if k!='errors'}


def windows(a):
    for block,order in enumerate(ORDER,1):
        for ms in order:
            mask=(a['ms']==ms)&(a['block']==block)
            assert np.array_equal(a['j'][mask],np.arange(COUNT+1))
            dt=np.diff(a['t'][mask])*1000
            assert np.min(dt)>0
            for phase in 'bc':
                v=a['i'+phase][mask][1:]
                z=(a[phase+'0'][mask][1:]+a[phase+'1'][mask][1:])/2
                dev=abs(v-np.median(v))
                yield dict(block=block,ms=ms,phase=phase,n=len(v),interval=np.median(dt),
                           p95_interval=np.percentile(dt,95),rate=1000/np.mean(dt),
                           mean=v.mean(),median=np.median(v),std=v.std(),p95=np.percentile(dev,95),
                           peak=max(dev),min_A=min(v),max_A=max(v),offset=z.mean(),
                           bus=a['vbus'][mask][1:].mean(),
                           **{f'n{k}':int(np.sum(dev>k/1000)) for k in (200,250,300)})


def save(path,rows):
    with open(path,'w') as f:
        out=csv.DictWriter(f, fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        for r in rows:
            out.writerow({k:round(v,8) if isinstance(v,float) else v for k,v in r.items()})


def summary(rows):
    for ms in PERIODS:
        for phase in 'bc':
            w=[r for r in rows if r['ms']==ms and r['phase']==phase]
            yield dict(ms=ms,phase=phase,n=sum(r['n'] for r in w),peak=max(r['peak'] for r in w),
                       **{k:np.mean([r[k] for r in w]) for k in ('rate','interval','mean','std','p95','offset','bus')},
                       **{k:sum(r[k] for r in w) for k in ('n200','n250','n300')})


if __name__=='__main__':
    a=read()
    rows=list(windows(a))
    save('windows.csv',rows)
    save('summary.csv',list(summary(rows)))
