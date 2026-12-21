import csv
import numpy as np


def read():
    return np.loadtxt('raw.csv',skiprows=1,delimiter=',').reshape(3,6,19,2,8,17,16)


def summary(d):
    for mode in range(3):
        for case in range(8):
            for i,tau in enumerate([-1,*range(5,21)]):
                group=d[mode,:,:,:,case,i,:].reshape(-1,16)
                assert np.all(group[:,5]==tau)
                row=dict(mode=mode,case=case,tau=tau)
                for col,name in enumerate('path back jerk5 jerk10 impact hits energy rms'.split(),6):
                    row[name]=round(np.percentile(group[:,col],95),7)
                row['miss_pct']=round(100*group[:,14].sum()/max(1,group[:,15].sum()),5)
                row['hit_pct']=round(100*np.mean(group[:,11]>0),5)
                yield row


if __name__=='__main__':
    rows=list(summary(read()))
    with open('summary.csv','w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
    d=read()
    with open('reversals.csv','w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['mode','case','tau','rpm','miss','total','miss_pct'])
        for mode in range(3):
            for case in range(4,8):
                for i,tau in enumerate([-1,*range(5,21)]):
                    for rpm in (1,2):
                        counts=d[mode,:,:,rpm-1,case,i,14:].sum(axis=(0,1)).astype(int)
                        out.writerow([mode,case,tau,rpm,*counts,round(100*counts[0]/counts[1],5)])
