"""Within-block fast minus slow differences. No assumption of independent USB rows."""
from report import read, windows, save, np


def paired(a):
    rows = list(windows(a))
    for phase in 'bc':
        for block in range(1,7):
            fast,slow = [next(r for r in rows if r['phase']==phase and r['block']==block and r['ms']==ms)
                         for ms in (0,30)]
            d = {k:fast[k]-slow[k] for k in ('mean','median','std','offset','bus')}
            d['before_correction'] = d['mean']+d['offset']
            for skip in (20,100):
                f,s = [a['i'+phase][(a['block']==block)&(a['ms']==ms)&(a['j']>skip)] for ms in (0,30)]
                d[f'skip{skip}'] = f.mean()-s.mean()
            yield dict(phase=phase,block=block,**d)


if __name__=='__main__':
    rows=list(paired(read()))
    save('paired.csv',rows)
    for p in 'bc':
        for k in list(rows[0])[2:]:
            v=np.array([r[k] for r in rows if r['phase']==p])*1000
            print(p,k,np.round([v.mean(),v.min(),v.max(),sum(v>0)],3))
