import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

d=np.genfromtxt('summary.csv',delimiter=',',names=True,dtype=None)
fig,axes=plt.subplots(1,3,figsize=(12,4.6))
for c,(ax,title) in enumerate(zip(axes,['Плавное торможение','С ровной скорости','С накопленным I = 6 мН·м'])):
    for m,label,color in [(3,'Шум по тактам и люфт','#1166ad'),(4,'Шум блоками по 1 мс и люфт','#bd512a'),
                          (1,'Шум без люфта','#008375')]:
        a=d[(d['mode']==m)&(d['case']==c)&(d['tau']>0)]
        ax.plot(a['tau'],a['p95'],label=label,color=color,lw=2.3)
    ax.set(title=title,xlabel='Постоянная затухания, мс',xticks=[5,50,100,150,200])
    ax.spines[['top','right']].set_visible(False)
    ax.grid(alpha=.22)
axes[0].set_ylabel('Путь колеса за 1 с, мм · P95')
fig.suptitle('После команды «ноль»   /   модель для 1 и 2 об/мин',fontsize=15)
fig.subplots_adjust(left=.07,right=.98,bottom=.25,top=.8,wspace=.27)
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=3,frameon=False)
fig.savefig('sweep.png',dpi=150)
