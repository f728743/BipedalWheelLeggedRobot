import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from analyse import *

rows=list(windows(load()))
stats=list(summaries(rows))
fig,axes=plt.subplots(2,3,figsize=(11,6),layout='constrained',sharex=True,sharey='col')
fig.suptitle('Правая Mini в IDLE  •  чтение фаз 40 раз в секунду')
for ax,title in zip(axes[0],['Среднее показание, мА','Разброс в окне (σ), мА','Отклонений более 0,25 А']):
    ax.set_title(title,fontsize=11)
for i,(p,color) in enumerate([('b','#195b85'),('c','#a5441a')]):
    axes[i,0].set_ylabel('Фаза '+p.upper(),color=color,fontsize=12)
    for ax,key in zip(axes[i],['mean','std','n250']):
        x=np.arange(3)
        y=np.array([r[key] for r in stats if r['phase']==p])
        if key=='n250':
            ax.bar(x,y,color=color,width=.45)
            for j,n in enumerate(y):
                ax.text(j,n+.08,str(n),ha='center')
            ax.set_ylim(0,1.3*max(r[key] for r in stats)+.4)
        else:
            for b in range(1,7):
                w={r['extra']:r[key] for r in rows if r['phase']==p and r['block']==b}
                ax.plot(x,[w[e]*1000 for e in LEVELS],'.-',lw=1,alpha=.32,color=color)
            ax.plot(x,y*1000,'o-',lw=2.2,color=color)
        ax.set_xticks(x,LEVELS)
        ax.set_xlim(-.48,2.48)
        ax.grid(axis='y',alpha=.18)
fig.supxlabel('Дополнительные чтения напряжения за интервал  •  тонкие линии — блоки, жирные — средние',fontsize=10)
fig.savefig(D/'load.png',dpi=150)
