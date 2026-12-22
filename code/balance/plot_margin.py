"""Число успешных восстановлений для каждой пары предела и угла."""
import csv
from collections import Counter
from matplotlib.colors import LinearSegmentedColormap
from margin import packs,caps,angles,np
from balance import plt

with open('margin.csv') as f:
    rows = list(csv.DictReader(f))
assert len(rows)==len(packs)*len(caps)*len(angles)*30
print(Counter(r['result'] for r in rows))
fig,axes = plt.subplots(1,2,figsize=(11,6),sharey=True)
colors = LinearSegmentedColormap.from_list('passes',['#f6ddd1','#f5eabb','#00665e'])
for pack,ax in zip(packs,axes):
    data = np.zeros((len(caps),len(angles)),int)
    for i,c in enumerate(caps):
        for j,a in enumerate(angles):
            group = [r for r in rows if r['pack']==pack and float(r['cap_Nm'])==c and int(r['angle_deg'])==a]
            assert len(group)==30 and {int(r['seed']) for r in group}==set(range(30))
            data[i,j] = sum(r['result']=='pass' for r in group)
        print(pack,c,*data[i])
    ax.imshow(data,cmap=colors,vmin=0,vmax=30,aspect='auto')
    ax.set_xticks(range(len(angles)),angles)
    ax.set_yticks(range(len(caps)),[str(c).replace('.',',') for c in caps])
    ax.set(title=pack,xlabel='Начальный наклон, °')
    for (i,j),n in np.ndenumerate(data):
        ax.text(j,i,str(n),ha='center',va='center',color='white' if n>=24 else '#182733')
axes[0].set_ylabel('Предел команды на колесо, Н·м')
fig.suptitle('Баланс в симуляции • успешные попытки из 30 со всеми пятью факторами',fontsize=14)
fig.tight_layout()
fig.savefig('margin.png',dpi=150)
