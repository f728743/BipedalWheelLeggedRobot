"""Без аргументов — сравнение. Для одной попытки укажите pack case seed из CSV."""
import csv
import sys
from imperfections import cases, model, gain, simulate, plt

packs = {'Tattu':3.867,'Molicel':4.512}
if len(sys.argv)>1:
    pack,name,seed = sys.argv[1:]
    m = model(packs[pack],.18)
    tr = simulate(m,gain(m),cases[name],int(seed))
    fig,axes = plt.subplots(4,1,sharex=True,figsize=(9,7))
    for ax,j,label in zip(axes,[2,3,4,5],['Наклон, °','Скорость, м/с','Момент, Н·м','Насыщение']):
        ax.plot(tr[:,0],tr[:,j],lw=.8)
        ax.set_ylabel(label)
        ax.grid(alpha=.25)
    axes[-1].set_xlabel('Время, с')
    fig.suptitle(f'{pack} • {name} • seed {seed}')
    fig.tight_layout()
    fig.savefig(f'{pack}-{name}-{seed}.png',dpi=140)
else:
    with open('sensitivity.csv') as f:
        rows = list(csv.DictReader(f))
    labels = {'mix':'Все пять факторов','without_dead':'Без мёртвой зоны',
              'without_delay_ms':'Без задержки и джиттера','fixed':'Без джиттера',
              'without_gap_deg':'Без люфта','without_ripple':'Без пульсаций',
              'without_imu_deg':'Без шума IMU'}
    fig,axes = plt.subplots(1,2,sharey=True,figsize=(9,4))
    for ax,pack,color in zip(axes,packs,['#177669','#315f99']):
        counts = []
        for name in labels:
            trials = [r for r in rows if r['pack']==pack and r['case']==name]
            assert len(trials)==30
            counts.append(sum(r['result']=='pass' for r in trials))
        bars = ax.barh(list(labels.values()),counts,color=color,height=.65)
        ax.bar_label(bars,padding=3)
        ax.set(xlim=(0,34),xticks=[0,10,20,30],title=pack)
    axes[0].invert_yaxis()
    fig.suptitle('Симуляция • успешные попытки из 30 при наклоне 3°')
    fig.tight_layout()
    fig.savefig('sensitivity.png',dpi=150)
