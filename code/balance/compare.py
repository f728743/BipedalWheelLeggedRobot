"""Сравнение на совпадающих условиях с разделением успеха и отсечки."""
from collections import defaultdict
import csv
from replay import key
from disturbances import events, limits, packs, levels, np
from balance import plt


def read(name):
    with open(name) as f:
        rows = list(csv.DictReader(f))
    result = {key(r):r for r in rows}
    assert len(result)==len(rows)
    return result


def stats(group):
    passed = lambda row: row['result']=='pass'
    cut = lambda row: row['result']=='cutoff'
    return [len(group),*(sum(test(a,b) for a,b in group) for test in (
        lambda a,b:passed(a),lambda a,b:passed(b),
        lambda a,b:passed(b) and not passed(a),lambda a,b:passed(a) and not passed(b),
        lambda a,b:cut(a),lambda a,b:cut(b),
        lambda a,b:cut(a) and not cut(b),lambda a,b:cut(b) and not cut(a)))]


if __name__=='__main__':
    old,new = read('disturbances.csv'),read('tuned.csv')
    expected = {(p,c,e,v,s) for p in packs for c in limits for e,v in events for s in range(30)}
    assert old.keys()==new.keys()==expected
    groups = defaultdict(list)
    for k,a in old.items():
        p,c,e,v,s = k
        b = new[k]
        for tag in [(),(p,),(e,),(c,),(e,v),(p,c,e,v)]:
            groups[tag].append((a,b))
    with open('comparison.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('group trials old_pass new_pass gained lost old_cut new_cut avoided added'.split())
        for tag,group in groups.items():
            label = ' '.join(map(str,tag)) or 'all'
            out.writerow([label,*stats(group)])
            if len(tag)<=1:
                print(label,*stats(group))
    fig,axes = plt.subplots(1,2,figsize=(11,4.6),sharey=True)
    titles = ['Покой','Толчок','Давление','Смещение ЦМ','Уклон','Обрыв команд','Обрыв и толчок']
    y = np.arange(len(titles))
    for ax,col,title in zip(axes,[1,5],['Успешные попытки','Достижение 30°']):
        for i,label,color in [(0,'Исходный','#8393a6'),(1,'Новый','#007867')]:
            values = [100*stats(groups[e,])[col+i]/len(groups[e,]) for e in levels]
            bars = ax.barh(y+(i-.5)*.37,values,.35,label=label,color=color)
            ax.bar_label(bars,fmt='%.1f',padding=3,fontsize=8)
        ax.set(yticks=y,yticklabels=titles,xlim=(0,115),title=title,xlabel='Доля попыток в группе, %')
    axes[0].invert_yaxis()
    fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',ncol=2,frameon=False)
    fig.tight_layout(rect=(0,0,1,.92))
    fig.savefig('comparison.png',dpi=150)
