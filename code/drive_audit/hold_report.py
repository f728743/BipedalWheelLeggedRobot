"""Offline checks for the two attended trials of 21 December."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from audit import json, np, Path, save

root = Path('20261221-195316')
before = json.loads((root/'backup.json').read_text())
assert len(before)==307 and before==json.loads(Path('20261221-194911/backup.json').read_text())
data = {'running': list(map(json.loads,(root/'samples.jsonl').read_text().splitlines()))}
for trial in ('zero','control'):
    folder = Path('hold-'+trial)
    for name in ('before','after'):
        assert before == json.loads((folder/(name+'.json')).read_text())
    rows = list(map(json.loads,(folder/'run.jsonl').read_text().splitlines()))[1:]
    assert rows[-1]['state']==1 and rows[-1]['phase']=='final'
    assert all(not any(r['errors']) for r in rows)
    data[trial] = [r for r in rows if r['phase']=='hold']
    assert all(abs(r['ki']-(.2 if trial=='control' else 0))<1e-7 for r in data[trial])
    assert [j for j,r in enumerate(data[trial]) if abs(r['iq'])>=.6] == (
        [len(data[trial])-1] if trial=='control' else [])

fig,axes=plt.subplots(2,1,figsize=(10,6),layout='constrained',sharex=True)
stats=[]
for key,rows in data.items():
    assert all(r['state']==8 and not any(r['errors']) and r['input_vel']==r['input_torque']==0 for r in rows)
    t,x,goal,iq,ref,integ = np.array([[r[k] for k in ('t','pos','goal','iq','ref','integral')] for r in rows]).T
    t -= t[0]
    err = 360*(x-goal)
    if key=='running':
        j = np.flatnonzero(np.diff(np.signbit(err)))+1
        print(len(j),np.mean(t[j[2:]]-t[j[:-2]]),sum(err[j]*integ[j]>0))
    else:
        color,label = ('#16638c','Ki = 0') if key=='zero' else ('#b54a16','Ki = 0,20')
        for ax,v in zip(axes,(err,iq)):
            ax.plot(t,v,color=color,label=label,lw=1)
    for window in ('full','first_2.65s'):
        mask = t<=2.6501 if window!='full' else np.ones(len(t),dtype=bool)
        stats.append(dict(trial=key,window=window,n=int(mask.sum()),duration_s=t[mask][-1],
                          span_deg=np.ptp(err[mask]),mean_error_deg=err[mask].mean(),
                          rms_error_deg=np.mean(err[mask]**2)**.5,iq_rms_A=np.mean(iq[mask]**2)**.5,
                          iq_peak_A=max(abs(iq[mask])),ref_peak_A=max(abs(ref[mask]))))
save('hold_results',stats)
fig.suptitle('Левый привод после IDLE  •  отсчёт от начала каждого удержания')
axes[0].set_ylabel('Ротор от цели, °')
axes[0].legend(loc='upper right',ncol=2)
axes[1].set(xlabel='Время, с',ylabel='Измеренный Iq, А')
for y in (.6,-.6):
    axes[1].axhline(y,ls='--',color='#98534b',lw=.8)
for ax in axes:
    ax.axvline(t[-1],ls=':',color='#b54a16')
    ax.grid(alpha=.15)
axes[1].scatter(t[-1],iq[-1],color='#b54a16')
axes[1].text(t[-1]+.08,.72,'Остановка при 0,757 А')
fig.savefig('hold_trials.png',dpi=150)
