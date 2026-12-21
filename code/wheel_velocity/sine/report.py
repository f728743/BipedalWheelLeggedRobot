import csv
import numpy as np

def load():
    return np.genfromtxt('raw.csv',names=True,delimiter=',',dtype=None,encoding='utf8')

def summarize(data):
    for rpm in range(1,21):
        a=data[data['rpm']==rpm]
        for hz in np.arange(.5,10.1,.5):
            f=a[a['hz']==hz]
            for policy in range(5):
                b=f[f['policy']==policy]
                # Robust centre on a circle. Ignore negligible fundamentals.
                lags=b['lag'][b['gain']>=.1]
                phase=delay=np.nan
                if len(lags)>=len(b)/2:
                    anchor=np.angle(np.mean(np.exp(1j*np.radians(lags))),deg=True)
                    phase=anchor+np.median((lags-anchor+180)%360-180)
                    phase=(phase+180)%360-180
                    delay=1000*phase/360/b['actual'][0]
                row=dict(rpm=rpm,hz=hz,actual=b['actual'][0],policy=policy,n=len(b),
                         lag=phase,delay_ms=delay,phase_n=len(lags),
                         over_pct=100*np.mean(b['overspeed']>0),miss_pct=10*np.mean(b['miss']))
                for k in ('gain','rotor','rmse','residual','jerk','impact','energy','saturation'):
                    row[k]=np.median(b[k])
                for k in ('gain','jerk','impact','energy','saturation'):
                    row[k+'_95']=np.percentile(b[k],95)
                row['gain_05']=np.percentile(b['gain'],5)
                yield row

if __name__=='__main__':
    rows=list(summarize(load()))
    with open('summary.csv','w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k:round(v,7) for k,v in row.items()})
