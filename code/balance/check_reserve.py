"""Проверка дополнительных пар и графики первых трёх секунд."""
import csv
from collections import defaultdict
from balance import plt, np
from early_validation import plant, system, mix, simulate
from reserve_validation import jobs, Early, Reserve
from reserve_compare import start_stats
from compare import read


def key(r):
    return r['pack'],float(r['cap_Nm']),int(r['offset_mm']),int(r['slope_deg']),int(r['seed'])


def verify():
    with open('reserve_validation.csv') as f:
        rows = list(csv.DictReader(f))
    log = {(key(r),r['version']):r for r in rows}
    assert len(log)==len(rows)==760
    assert set(log)=={(k,v) for k in jobs() for v in ('Early','Reserve')}
    with open('early_validation.csv') as f:
        base = {key(r):r for r in csv.DictReader(f) if r['version']=='Early'}
    assert len(base)==260
    groups = defaultdict(list)
    for k in jobs():
        a,b = log[k,'Early'],log[k,'Reserve']
        if k in base:
            for field in ('relative','error_deg','tail_m','tail_mps'):
                assert a[field]==base[k][field]
        for r in (a,b):
            assert r['relative']=='pass' and float(r['tail_mps'])<=.05
            assert float(r['error_deg'])<=1 and float(r['tail_m'])<=.1
            assert min(float(r['margin_Nm']),float(r['command_margin_Nm']))>=0
        if k[2]*k[3]<0:
            label = 'original' if k[4]<900 else 'repeat' if k[4]<1000 else 'new'
            groups[label].append((a,b))
        else:
            assert all(a[field]==b[field] for field in a if field!='version')
    for label,pairs in groups.items():
        print(label,len(pairs),np.round(start_stats(pairs),6))
    return key(max(groups['original'],key=lambda pair:float(pair[0]['first_mps']))[0])


def plot(k):
    fig,axes = plt.subplots(3,2,figsize=(11,8),sharex=True,layout='constrained')
    base = read('reserve_base.csv')
    worst = max((key for key in base if key[:4]==('Molicel',.3,'offset_mm',20.)),
                key=lambda key:float(base[key]['first_mps']))
    for col,(pack,cap,dx,slope,seed) in enumerate((k,('Molicel',.3,20,0,worst[-1]))):
        for factory,color in ((Early,'#b84c17'),(Reserve,'#007670')):
            ctrl = factory(pack)
            angles = []

            def record(*args):
                cmd = ctrl(*args)
                angles.append(np.degrees(ctrl.angle))
                return cmd

            tr = simulate(plant(pack,dx,slope),system(pack)[1],mix,seed,cap,angle=0,controller=record)
            for ax,data in zip(axes[:,col],(angles,abs(tr[:,3])*100,cap-abs(tr[:,4]))):
                ax.plot(tr[:,0],data,lw=1.1,color=color,label=factory.__name__)
                ax.set_xlim(0,3)
                ax.grid(alpha=.2)
        axes[0,col].set_title(f'{pack} · {dx:+} мм · {slope:+}° · {cap} Н·м · seed {seed}'.replace('.',','))
        for ax,label in zip(axes[:,col],('Поправка, °','Модуль скорости, см/с','Запас момента, Н·м')):
            ax.set_ylabel(label)
        axes[2,col].set(xlabel='Время, с',ylim=(0,cap+.01))
    axes[1,0].legend()
    fig.suptitle(f'MuJoCo · первые 3 с')
    fig.savefig('reserve.png',dpi=150)


if __name__ == '__main__':
    plot(verify())
