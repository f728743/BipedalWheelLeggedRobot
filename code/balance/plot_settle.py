"""Скорость в худшей паре Reserve и парные результаты проверки измерений."""
import csv
from balance import plt, np
from compare import read
from disturbances import experiment
from settle import Reserve, Settle
from speed_errors import profiles


def label(kind,value):
    names = {'noise_mps':'Шум σ','bias_mps':'Смещение','scale_pct':'Масштаб','delay_ms':'Задержка'}
    if kind=='exact':
        return 'Точная скорость'
    if kind.endswith('_mps'):
        return f'{names[kind]} {value*1000:g} мм/с'
    return f'{names[kind]} {value:g} '+('мс' if kind=='delay_ms' else '%')


def plot():
    old = read('reserve.csv')
    k = max((k for k in old if k[2:4]==('offset_mm',20.) and k[1]>=.3),
            key=lambda k:float(old[k]['tail_mps']))
    fig,(ax,bx) = plt.subplots(1,2,figsize=(12,5.6),layout='constrained',
                               gridspec_kw={'width_ratios':[1.35,1]})
    for factory,color in ((Reserve,'#b84c17'),(Settle,'#007670')):
        tr,_ = experiment(*k,controller=factory(k[0]))
        ax.plot(tr[:,0],100*tr[:,3],lw=1.3,color=color,label=factory.__name__)
    ax.fill_between([3,5],-5,5,color='#009779',alpha=.07)
    ax.axvline(3,color='#44505a',ls=':')
    ax.set(xlim=(2.6,5),ylim=(-6,6),xlabel='Время, с',ylabel='Скорость оси, см/с',
           title=f'{k[0]} · +20 мм · {k[1]} Н·м · seed {k[4]}'.replace('.',','))
    ax.legend(loc='upper right')
    ax.grid(alpha=.2)
    with open('speed_compare.csv') as f:
        rows = [r for r in csv.DictReader(f) if r['group']=='all']
    data = np.array([[int(r['old_pass']),int(r['new_pass'])] for r in rows])
    bx.imshow(data,cmap='Blues',vmin=0,vmax=130,aspect='auto')
    bx.set_xticks([0,1],['Reserve','Settle'])
    bx.set_yticks(range(len(rows)),[label(*p) for p in profiles])
    bx.tick_params(length=0,pad=7)
    bx.xaxis.tick_top()
    bx.set_title('Успехи из 120 на профиль',pad=10)
    for (i,j),v in np.ndenumerate(data):
        bx.text(j,i,str(v),ha='center',va='center',color='white' if v>=80 else '#122542')
    fig.savefig('settle.png',dpi=150)


if __name__ == '__main__':
    plot()
