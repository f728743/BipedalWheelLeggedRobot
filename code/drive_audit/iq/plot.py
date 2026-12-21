import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from investigate import HERE, bounds, np, samples

fig,(top,bot)=plt.subplots(2,1,figsize=(10,6.6),layout='constrained')
t,i,r,*_ = samples('Ki20-pm').T
t -= t[0]
top.scatter(t,i,s=10,color='#145787',label='Измеренный Iq')
top.scatter(t,r,s=8,color='#009578',label='Задание Iq')
top.axhline(.6,ls='--',color='#b34320',label='Порог скрипта +0,60 А')
top.scatter(t[-1],i[-1],color='#b34320',zorder=3)
top.annotate('0,757 А',(t[-1],i[-1]),xytext=(-55,-1),textcoords='offset points')
top.set(xlabel='Время с начала удержания, с',ylabel='Ток, А',title='Левое колесо  •  Ki = 0,20  •  отдельные чтения USB')
top.legend(ncol=3,loc='lower left',fontsize=9)
top.set_ylim(-.69,.86)
rows=list(bounds())
x = sorted({b['delay_ticks'] for b in rows})
for metric,label,color in [('max_100ms_A','Только команда','#145787'),('combined_A','Команда и округление АЦП','#009578')]:
    y = [max(r[metric] for r in rows if r['delay_ticks']==d) for d in x]
    bot.plot(x,y,'o-',label=label,color=color)
bot.axhline(i[-1],ls='--',color='#b34320',label='Пик USB')
bot.set(xticks=x,ylim=(0,.85),xlabel='Задержка напряжения, такты по 125 мкс',ylabel='Модуль тока, А',
        title='Модель RL  •  верхняя оценка за 100 мс по пяти вариантам обмотки')
bot.legend(loc='lower left',ncol=3,fontsize=9)
for ax in (top,bot):
    ax.grid(axis='y',alpha=.2)
fig.savefig(HERE/'iq.png',dpi=150)
