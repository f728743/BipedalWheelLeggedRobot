import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from model import BASE, HZ, RPM, MM, OUT, simulate, profile

fig, axes = plt.subplots(2,2,figsize=(11,6.6),layout='constrained')
for row,rpm in enumerate((1,2)):
    a,b = axes[row]
    refs = profile(rpm,HZ)[:int(1.8*HZ)]
    a.plot([i/HZ for i in range(len(refs))],[v*RPM for v in refs],
           '--',color='#334155',label='Задание')
    for ki,color in zip((.05,.2,.4),('#dc7322','#1267b2','#008771')):
        t,v,*_ = zip(*simulate(refs,ki))
        a.plot(t,[s*RPM for s in v],color=color,label=f'Ki = {ki:g}')
    for initial,color in zip((0,.0025,.006),('#7852ac','#1267b2','#c63343')):
        t,_,_,x,_ = zip(*simulate([0.]*2000,.2,BASE,HZ,rpm/RPM,initial))
        b.plot([s*1000 for s in t],[d*MM for d in x],color=color,
               label=f'I₀ = {initial*1000:g} мН·м')
    a.set(ylabel='Скорость, об/мин',xlabel='Время с начала разгона, с',xlim=(0,1.8))
    b.set(ylabel='Путь по ободу, мм',xlabel='Время после команды «ноль», мс',xlim=(0,250))
    for ax,title in ((a,'Разгон до'),(b,'Резкая остановка с')):
        ax.set_title(f'{title} {rpm} об/мин'+('   ·   Ki = 0.2' if ax is b else ''),
                     loc='left',fontweight='bold')
        ax.grid(alpha=.18)
        ax.spines[['right','top']].set_visible(False)
        ax.set_ylim(0,ax.get_ylim()[1]*1.3)
        ax.legend(ncol=4,fontsize=8,frameon=False,loc='upper left',columnspacing=1)
fig.suptitle('Модель VELOCITY_CONTROL   /   идеальная передача 8:1',fontsize=15)
fig.savefig(OUT/'comparison.png',dpi=150)
