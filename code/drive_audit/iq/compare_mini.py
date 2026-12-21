"""Offline left/right comparison. Run from code/drive_audit/iq."""
from phase_report import AUDIT, load, np, json, save
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

D = AUDIT/'iq'
sides = [
    ('left','Левая',AUDIT/'20261221-200730',D/'idle-20261221-201047',AUDIT/'phases-20261221-201112.jsonl'),
    ('right','Правая',AUDIT/'right-20261221-201443',D/'right-idle-20261221-201510',AUDIT/'right-phases-20261221-201522.jsonl')
]


def compare():
    fig,axes = plt.subplots(2,2,figsize=(11,6),layout='constrained',sharey=True,sharex=True)
    stats, configs, events = [], [], []
    for col,(side,label,hold,folder,repeat) in enumerate(sides):
        cfg = json.loads((hold/'backup.json').read_text())
        configs.append(cfg)
        assert len(cfg)==307 and cfg['axis0.config.can_node_id']==col+1
        for f in ('before.json','after.json'):
            assert json.loads((folder/f).read_text())==cfg
        for f,state in [('initial',8),('released',1),('final',1)]:
            row=json.loads((folder/(f+'.json')).read_text())
            assert row['state']==state and not any(row['errors'])
        fields=json.loads((hold/'current_fields.json').read_text())['readings']
        assert np.isclose(fields['motor.phase_current_rev_gain']['value'],.0125)
        assert fields['current_control.I_measured_report_filter_k']['value']==1
        active=load(hold/'samples.jsonl')
        assert np.all(active['state']==8) and not active['errors'].any()
        print(side,'hold',len(active['t']),360*np.ptp(active['pos']),max(abs(active['iq'])))
        for window,file in enumerate([folder/'samples.jsonl',repeat],1):
            a=load(file)
            assert np.all(a['state']==1) and not a['errors'].any()
            assert all(np.ptp(a[k])==0 for k in ('iq','id','ref'))
            t=a['t']-a['t'][0]
            assert min(np.diff(t))>0
            for index,p in enumerate('bc'):
                y=a['i'+p]
                z=(a[p+'0']+a[p+'1'])/2
                raw=(y+z)/(3.3/4096/80/.0005)
                grid=max(abs(raw-np.rint(raw)))
                assert grid<.1
                delta=abs(y-np.median(y))
                hits=np.flatnonzero(delta>.25)
                stats.append(dict(side=side,window=window,phase=p,n=len(t),seconds=t[-1],
                                  median_dt_ms=1000*np.median(np.diff(t)),mean_A=y.mean(),
                                  std_A=y.std(),min_A=y.min(),max_A=y.max(),median_A=np.median(y),
                                  p95_abs_dev_A=np.percentile(delta,95),n200=int(sum(delta>.20)),
                                  n250=len(hits),n300=int(sum(delta>.30)),offset_A=z.mean(),
                                  offset_span_A=np.ptp(z),grid_error=grid,mean_V=a['vbus'].mean()))
                for j in hits:
                    events.append(dict(side=side,window=window,phase=p,index=int(j),t_s=t[j],
                                       value_A=y[j],abs_dev_A=delta[j],bus_V=a['vbus'][j]))
                ax=axes[index,col]
                u=t+6.4*(window-1)
                ax.scatter(u,y,s=3,color='#266390')
                ax.scatter(u[hits],y[hits],s=20,color='#ba4219')
                ax.plot([u[0],u[-1]],[np.median(y)]*2,color='#108260')
                if window==1:
                    ax.axvspan(6,6.4,color='#eeeeee')
                    ax.grid(axis='y',alpha=.2)
                    ax.set_xticks([0,2,4,6,7.4,9.4,11.4],['0','2','4','6','1','3','5'])
                    if not index:
                        ax.set_title(label+' Mini')
                    else:
                        ax.set_xlabel('Время от начала каждого окна, с')
                    if not col:
                        ax.set_ylabel('Фаза '+p.upper()+', А')
    print('differences',[(k,v,configs[1][k]) for k,v in configs[0].items() if v!=configs[1][k]])
    save('mini_windows.csv',stats)
    save('mini_events.csv',events)
    fig.suptitle('IDLE  •  отклонения более 0,25 А от медианы окна отмечены оранжевым')
    fig.savefig(D/'mini.png',dpi=150)


if __name__=='__main__':
    compare()
