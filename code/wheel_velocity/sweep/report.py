import numpy as np
import csv

def summary(data):
    for mode in range(6):
        group=data[data['mode']==mode]
        for case in range(3):
            block=group[group['case']==case]
            for tau in np.unique(block['tau']):
                b=block[block['tau']==tau]
                q=lambda k,p=95:np.percentile(b[k],p)
                yield dict(mode=mode,case=case,tau=tau,n=len(b),
                           median=q('wheel_mm',50),p95=q('wheel_mm'),
                           worst=b['wheel_mm'].max(),back95=q('reverse_mm'),
                           max_back=b['reverse_mm'].max(),late95=q('late_mm'),
                           rotor95=q('rotor_mm'),peak_count=sum(b['peak_est']>.96),
                           err95=np.percentile(abs(b['err_mm']),95))

if __name__=='__main__':
    data=np.genfromtxt('raw.csv',delimiter=',',names=True,dtype=None)
    rows=list(summary(data))
    with open('summary.csv','w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({k:round(v,7) for k,v in row.items()})
