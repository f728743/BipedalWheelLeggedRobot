"""Два числа в ячейке — прошли и достигли отсечки."""
import csv
from collections import defaultdict, Counter
from itertools import product
from disturbances import events, levels, limits, packs, np, experiment
from balance import plt

groups = defaultdict(dict)
with open('disturbances.csv') as f:
    for r in csv.DictReader(f):
        key = (r['event'],float(r['level']),float(r['cap_Nm']),r['pack'])
        assert int(r['seed']) not in groups[key]
        groups[key][int(r['seed'])] = r['result']
assert len(groups)==len(events)*len(limits)*len(packs)
with open('disturbance_summary.csv','w',newline='') as f:
    out = csv.writer(f,lineterminator='\n')
    out.writerow(['event','level','cap_Nm','pack','pass','outside','cutoff'])
    for (name,v),c,p in product(events,limits,packs):
        group = groups[name,v,c,p]
        assert set(group)==set(range(30))
        counts = Counter(group.values())
        a,b = counts['pass'],counts['cutoff']
        out.writerow([name,v,c,p,a,30-a-b,b])

titles = ['Толчок 0,1 с · Н','Давление 2 с · Н','Смещение ЦМ корпуса · мм',
          'Уклон · °','Потеря команд · мс','Потеря команд при толчке 5 Н · мс']
fig,axes = plt.subplots(3,2,figsize=(14,11))
for ax,(name,values),title in zip(axes.flat,list(levels.items())[1:],titles):
    colors = np.zeros((len(values),12,3))
    for i,v in enumerate(values):
        for j,(p,c) in enumerate(product(packs,limits)):
            counts = Counter(groups[name,v,c,p].values())
            a,b = counts['pass'],counts['cutoff']
            colors[i,j] = np.array([a,30-a-b,b]) @ np.array(
                [[.57,.85,.76],[1,.88,.57],[.98,.65,.59]])/30
            ax.text(j,i,f'{a}/{b}',ha='center',va='center',fontsize=9)
    ax.imshow(colors,aspect='auto')
    ax.axvline(5.5,color='white',lw=4)
    ax.set_xticks(range(12),[str(c).replace('.',',') for c in limits]*2,fontsize=9)
    ax.set_yticks(range(len(values)),[str(v).replace('.',',') for v in values])
    ax.set_title(title,pad=24,fontweight='bold')
    for x,p in zip([.25,.75],packs):
        ax.text(x,1.025,p,transform=ax.transAxes,ha='center')
fig.suptitle('Из 30 попыток     •     прошли / достигли 30°     •     остальные вышли за допуски без отсечки',fontsize=15)
fig.supxlabel('Предел команды на одно колесо, Н·м')
fig.tight_layout()
fig.savefig('disturbances.png',dpi=140)

fig,axes = plt.subplots(3,2,sharex=True,figsize=(11,7))
for col,p in enumerate(packs):
    for c,color in [(.3,'#267470'),(.5,'#b64423')]:
        tr,start = experiment(p,c,'pressure_N',4,0)
        for ax,j,lim,label in zip(axes[:,col],[2,1,3],[1,.1,.05],['Наклон, °','Смещение, м','Скорость, м/с']):
            ax.plot(tr[:,0],tr[:,j],color=color,label=f'{c} Н·м',lw=1)
            if c==.3:
                ax.axvspan(1,3,color='#e7e4dc')
                ax.fill_between([start/200,9],-lim,lim,color='#d2e8fa')
                ax.grid(alpha=.2)
                if col==0:
                    ax.set_ylabel(label)
    axes[0,col].set_title(p)
    axes[0,col].legend()
    axes[-1,col].set(xlim=(0,9),xlabel='Время, с')
fig.suptitle('Давление 4 Н с 1 до 3 с • допуски с 6 с • seed 0')
fig.tight_layout()
fig.savefig('pressure.png',dpi=130)
