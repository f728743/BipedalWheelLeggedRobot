import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

x=np.genfromtxt('summary.csv',names=True,delimiter=',').reshape(20,20,5)
fig,axes=plt.subplots(2,2,figsize=(11,7))
for ax,key,title in zip(axes.flat,['gain','lag','miss_pct','energy_95'],
        ['Амплитуда колеса, % задания','Отставание фазы, °',
         'Пропущенные полупериоды, %','Потери при контактах за цикл, мкДж · P95']):
    for j,(color,label) in enumerate(zip(['#324059','#d6972e','#b13d68','#008372','#806bc2'],
            ['PI','На нуле','При смене знака','При встречном моменте','Без I'])):
        a=x[1,:,j]
        ax.plot(a['hz'],a[key]*(100 if key=='gain' else 1),label=label,color=color,
                ls='--' if j==1 else '-',lw=2.3 if j in (0,3) else 1.6)
    if key in ['gain','lag']:
        ax.axhline(70.71 if key=='gain' else 45,color='gray',ls=':',lw=1)
    ax.set_title(title,loc='left',fontsize=12)
    ax.set(xlim=(.5,10),xticks=[.5,1,2,3,4,5,6,7,8,9,10],xlabel='Частота, Гц',ylim=(0,None))
    ax.grid(alpha=.18)
    ax.spines[['top','right']].set_visible(False)
fig.suptitle('Синус ±2 об/мин   /   отклик колеса с люфтом и шумом',fontsize=16)
fig.subplots_adjust(top=.87,bottom=.15,left=.065,right=.985,wspace=.16,hspace=.46)
fig.legend(*axes[0,0].get_legend_handles_labels(),loc='lower center',ncol=5,frameon=False)
fig.savefig('sine.png',dpi=150)
