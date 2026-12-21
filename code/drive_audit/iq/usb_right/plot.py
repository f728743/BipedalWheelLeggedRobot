import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from report import read, windows, summary, PERIODS, np

w=list(windows(read()))
s=list(summary(w))
fig,axes=plt.subplots(1,3,figsize=(11,4.4),layout='constrained')
fig.suptitle('Правая Mini в IDLE  •  по 1 200 отсчётов на фазу и режим')
x=np.arange(3)
for ax,(key,title) in zip(axes, [('mean','Среднее показание, мА'),
                                 ('std','Разброс в окне (σ), мА'),
                                 ('n250','Отклонений более 0,25 А')]):
    for phase,dx,color in [('b',-.13,'#286390'),('c',.13,'#b34c17')]:
        y=np.array([r[key] for r in s if r['phase']==phase])
        if key=='n250':
            ax.bar(x+dx,y,width=.24,color=color,label='Фаза '+phase.upper())
            for j,n in enumerate(y):
                ax.text(j+dx,n+.1,str(n),ha='center',color=color)
        else:
            for block in range(1,7):
                by_ms={r['ms']:r[key] for r in w if r['block']==block and r['phase']==phase}
                ax.scatter(x+dx,[by_ms[m]*1000 for m in PERIODS],s=20,color=color,alpha=.4)
            ax.plot(x+dx,1000*y,marker='_',ms=17,mew=3,ls='none',color=color,label='Фаза '+phase.upper())
    ax.set_xticks(x,[f"{r['rate']:.1f}".replace('.',',') for r in s[::2]])
    ax.set_xlim(-.5,2.5)
    ax.set_title(title,fontsize=11)
    ax.grid(axis='y',alpha=.15)
    ax.margins(y=.18)
axes[0].legend(ncol=2,fontsize=8,loc='best')
fig.supxlabel('Средняя частота опроса, строк/с   •   Точки — отдельные окна, черта — среднее шести окон',fontsize=10)
fig.savefig('rates.png',dpi=150)
