import csv
from recovery import Recovery, Sharp
from balance import plt
from compare import read
from disturbances import experiment, metrics, np
from tuned import Controller


def regressions():
    a,b = read('disturbances.csv'),read('tuned.csv')
    return [k for k in a if k[2]=='push_N' and a[k]['result']!='cutoff' and b[k]['result']=='cutoff']


if __name__=='__main__':
    cases = regressions()
    assert len(cases)==29
    variants = {'original':None,'tuned':{},'no_filter':dict(filtered=False),
                'fixed':dict(adaptive=False),'no_i':dict(integral=False),'old_q':dict(index=0)}
    with open('diagnosis.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow(['pack','cap','force','seed',*variants,'end','first_diff','delta_impulse','delta_deg','tilt_1.2','velocity_1.2','cutoff_deg','sharp','recovery','peak_m','peak_deg','start_s','last_bad_s'])
        fig,axes = plt.subplots(2,2,figsize=(11,6),sharex=True)
        for k in cases:
            traces,results = [],[]
            for opts in variants.values():
                tr,start = experiment(*k,controller=Controller(k[0],**opts) if opts is not None else None)
                traces.append(tr)
                results.append(metrics(tr,start)[0])
            a,b = traces[:2]
            assert results[0]!='cutoff' and results[1]=='cutoff'
            t = np.flatnonzero(abs(a[:,4][:len(b)]-b[:,4])>1e-8)[0]
            first,start = experiment(*k,controller=Sharp(k[0]))
            new,start = experiment(*k,controller=Recovery(k[0]))
            assert np.max(abs(new[:,4]))<=k[1]
            assert b[239,2]<0 and b[239,3]>0
            active = np.flatnonzero(abs(new[:,3])>min(1.8,1.4+2*k[1])*k[1])
            t0 = new[active[0],0] if active.size else None
            bad = np.any(abs(new[:,[2,1,3]])>[1,.1,.05],axis=1)
            last_bad = new[bad,0][-1]-1.1 if bad.any() else None
            ax = axes.flat[[5,10,15,20].index(k[3])]
            for tr,color,label in [(b,'#b44a29','Предыдущий'),(new,'#00776b','С коррекцией')]:
                ax.plot(tr[:,0]-1,tr[:,2],color=color,lw=1,alpha=.72,label=label)
            out.writerow([k[0],k[1],k[3],k[4],*results,b[-1,0],b[t,0],
                          .005*sum(b[200:220,4]-a[200:220,4]),b[219,2]-a[219,2],b[239,2],b[239,3],b[-1,2],
                          metrics(first,start)[0],metrics(new,start)[0],max(abs(new[:,1])),max(abs(new[:,2])),t0,last_bad])
        for ax,force in zip(axes.flat,[5,10,15,20]):
            ax.set(xlim=(0,2),ylim=(-32,32),title=f'{force} Н • {sum(k[3]==force for k in cases)} случаев')
            ax.axvspan(0,.1,color='#dadada',alpha=.5)
            ax.grid(alpha=.2)
        fig.supylabel('Наклон корпуса, °')
        fig.supxlabel('Время от начала толчка, с')
        handles,labels = axes.flat[0].get_legend_handles_labels()
        fig.legend(handles[:2],labels[:2],loc='upper center',ncol=2,frameon=False)
        fig.tight_layout(rect=(0,0,1,.93))
        fig.savefig('diagnosis.png',dpi=150)
