import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from policies import compare
from model import OUT

fig, axes = plt.subplots(1,2,figsize=(11,4.6))
for p,label,color in [('PI','Обычный PI','#35465b'),('cap4','Предел 4 мН·м','#d48616'),
                      ('reset','Сброс','#b33556'),('fade50','Затухание 50 мс','#008577')]:
    trace = []
    compare(1,p,case='loaded',trace=trace)
    t,v,x,m = zip(*trace)
    for ax,y in zip(axes,(x,m)):
        ax.plot([a*1000 for a in t],y,label=label,color=color,lw=2.3)
for ax,title in zip(axes,('Путь по ободу, мм','Момент регулятора, мН·м')):
    ax.set_title(title,loc='left',fontweight='bold')
    ax.set(xlim=(0,300),xlabel='Время после команды «ноль», мс')
    ax.grid(alpha=.2)
    ax.spines[['right','top']].set_visible(False)
fig.suptitle('Модель остановки с 1 об/мин   ·   начальный I = 6 мН·м до ограничения',fontsize=14)
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=4,frameon=False)
fig.subplots_adjust(bottom=.24,top=.81,left=.07,right=.98)
fig.savefig(OUT/'policies.png',dpi=150)
