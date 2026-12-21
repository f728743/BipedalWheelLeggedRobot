import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from audit import SNAP, Path, np, save

folder = Path('20261221-194911')
cfg = json.loads((folder/'backup.json').read_text())
print('diff', [k for k in cfg if cfg[k]!=SNAP[k]])
a = list(map(json.loads,(folder/'samples.jsonl').read_text().splitlines()))
t,x,goal,i,ref,iq = np.array([[r[k] for k in ('t','pos','goal','integral','ref','iq')] for r in a]).T
x -= goal
t -= t[0]
cross = np.flatnonzero(np.diff(np.signbit(x)))+1
print('period',np.mean(t[cross[2:]]-t[cross[:-2]]))
save('crossings',[dict(t=t[j],direction=np.sign(x[j]),integral_mNm=1000*i[j],
                       ref_A=ref[j],iq_A=iq[j]) for j in cross])
# Integral of the velocity error from position changes and held target.
dt = np.diff(t)
pred = .2*(-30*(x[1:]+x[:-1])/2*dt-np.diff(x))
print('step RMSE mNm',1000*np.mean((pred-np.diff(i))**2)**.5)
print('std(ref),std(iq)',ref.std(),iq.std())
fig,axes=plt.subplots(3,1,sharex=True,figsize=(10,6),layout='constrained')
fig.suptitle('Левый привод  •  удержание позиции  •  USB 19:49:11 МСК')
for ax in axes:
    ax.axhline(0,color='#688298',lw=.8)
    for j in cross:
        ax.axvline(t[j],color='#8090a0',alpha=.4,ls=':')
    ax.grid(axis='y',alpha=.18)
axes[0].plot(t,x*360,color='#124d83')
axes[0].set_ylabel('Ротор от цели, °')
axes[1].plot(t,i*1000,color='#a54215')
axes[1].scatter(t[cross],i[cross]*1000,color='#a54215')
axes[1].set_ylabel('Интегратор, мН·м')
axes[2].plot(t,iq,color='#609b94',lw=1,label='Измерение')
axes[2].plot(t,ref,color='#183c68',lw=.9,label='Задание')
axes[2].legend(ncol=2,loc='upper right',fontsize=8)
axes[2].set(xlabel='Время от начала серии, с',ylabel='Iq, А')
fig.savefig('hold.png',dpi=150)
