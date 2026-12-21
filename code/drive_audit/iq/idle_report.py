"""Offline comparison of passive phase telemetry before and after release."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from phase_report import AUDIT, load, json, np, save

folder = AUDIT/'iq/idle-20261221-201047'
files = {'hold': AUDIT/'phases-20261221-200753.jsonl',
         'idle1': folder/'samples.jsonl', 'idle2': AUDIT/'phases-20261221-201112.jsonl'}
step = 3.3/4096/80/.0005


def report():
    cfg = json.loads((folder/'before.json').read_text())
    assert len(cfg)==307 and cfg == json.loads((folder/'after.json').read_text())
    assert cfg == json.loads((AUDIT/'20261221-200730/backup.json').read_text())
    for name,state in [('initial',8),('released',1),('final',1)]:
        row=json.loads((folder/(name+'.json')).read_text())
        assert row['state']==state and not any(row['errors'])
    fig,axes = plt.subplots(2,2,figsize=(11,5.6),sharey=True,layout='constrained')
    stats,events = [],[]
    held = []
    for name,path in files.items():
        a = load(path)
        idle = name!='hold'
        assert np.all(a['state']==(1 if idle else 8)) and not a['errors'].any()
        t = a['t']-a['t'][0]
        assert np.all(np.diff(t)>0)
        if idle:
            held.append([a[k][0] for k in ('iq','id','ref')])
            assert all(np.ptp(a[k])==0 for k in ('iq','id','ref'))
        for index,p in enumerate('bc'):
            v = a['i'+p]
            zero = (a[p+'0']+a[p+'1'])/2
            raw = (v+zero)/step
            codes = np.rint(raw)
            residual = np.max(abs(raw-codes))
            assert residual < .1
            j = np.flatnonzero(abs(v-np.median(v))>.25)
            stats.append(dict(series=name,phase=p,n=len(t),duration_s=t[-1],mean_A=v.mean(),
                              std_A=v.std(),median_A=np.median(v),min_A=min(v),max_A=max(v),
                              mean_after_1s_A=v[t>=1].mean(),offset_span_A=np.ptp(zero),
                              max_grid_error=residual,events=len(j),rotor_span_deg=360*np.ptp(a['pos'])))
            for k in j:
                if not 0<k<len(t)-1:
                    continue
                events.append(dict(series=name,phase=p,index=int(k),t_s=t[k],value_A=v[k],
                                   preceding_A=v[k-1],following_A=v[k+1],
                                   code_delta=int(codes[k]-codes[k-1]),offset_delta_A=zero[k]-zero[k-1],
                                   bracket_delta_A=a[p+'1'][k]-a[p+'0'][k],bus_V=a['vbus'][k]))
            if idle:
                ax=axes[index,0 if name=='idle1' else 1]
                ax.scatter(t,v,s=4,color='#245684')
                ax.scatter(t[j],v[j],s=20,color='#c0471a')
                ax.axhline(np.median(v),color='#168674',lw=1)
                ax.grid(alpha=.18)
                if index==0:
                    ax.set_title('20:10:47  •  после снятия удержания' if name=='idle1' else '20:11:12  •  повторный опрос')
                else:
                    ax.set_xlabel('От начала серии, с')
                if name=='idle1':
                    ax.set_ylabel('Фаза '+p.upper()+', А')
    assert held[0]==held[1]
    fig.suptitle('IDLE  •  отклонения более 0,25 А от медианы отмечены оранжевым')
    fig.savefig(folder/'phases.png',dpi=150)
    save('idle_summary.csv',stats)
    save('idle_events.csv',events)


if __name__=='__main__':
    report()
