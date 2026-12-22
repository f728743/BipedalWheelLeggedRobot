"""Строго парное сравнение четырёх журналов. В графике только три основные версии."""
import csv
from collections import defaultdict, Counter
from compare import read, stats, events, limits, packs, levels, plt, np
from diagnose import regressions
from replay import trial
from recovery import Recovery


def verify(logs):
    expected = {(p,c,e,v,s) for p in packs for c in limits for e,v in events for s in range(30)}
    assert len(expected)==10440
    for log in logs.values():
        assert log.keys()==expected
    with open('diagnosis.csv') as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==29
    selected = set()
    for r in rows:
        k = r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed'])
        selected.add(k)
        for version in logs:
            assert logs[version][k]['result']==r[version]
    assert selected==set(regressions())
    for p in packs:
        for e,values in levels.items():
            k = p,.3,e,values[-1],0
            row = logs['recovery'][k]
            check = trial(k,Recovery)
            assert check[5]==row['result']
            np.testing.assert_allclose(check[6:],list(map(float,list(row.values())[6:])),equal_nan=True)


if __name__=='__main__':
    logs = {version:read(name+'.csv') for version,name in
            [('original','disturbances'),('tuned','tuned'),('sharp','sharp'),('recovery','recovery')]}
    verify(logs)
    groups = defaultdict(list)
    for k in logs['original']:
        p,c,e,v,s = k
        for tag in [(),(p,),(c,),(e,),(e,v),(p,c,e,v)]:
            groups[tag].append(k)
    with open('recovery_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('reference group trials old_pass new_pass gained lost old_cut new_cut avoided added'.split())
        for version in ('original','tuned','sharp'):
            for tag,keys in groups.items():
                label = ' '.join(map(str,tag)) or 'all'
                result = stats([(logs[version][k],logs['recovery'][k]) for k in keys])
                out.writerow([version,label,*result])
                if not tag or (version=='tuned' and len(tag)==1):
                    print(version,label,*result)
    fig,axes = plt.subplots(1,2,figsize=(10,5),sharey=True)
    y = np.arange(5)
    for ax,metric,title in zip(axes,['pass','cutoff'],['Полностью прошли','Достигли 30°']):
        for i,(version,label,color) in enumerate([('original','Исходный','#8795a7'),
                ('tuned','Предыдущий','#c66a38'),('recovery','С коррекцией','#047660')]):
            counts = [sum(logs[version][k]['result']==metric for k in groups['push_N',v])
                      for v in levels['push_N']]
            bars = ax.barh(y+.25*(i-1),counts,.24,label=label,color=color)
            ax.bar_label(bars,padding=3,fontsize=8)
        ax.set(yticks=y,yticklabels=[f'{v} Н' for v in levels['push_N']],xlim=(0,410),
               title=title,xlabel='Попытки из 360')
    axes[0].invert_yaxis()
    fig.legend(*axes[0].get_legend_handles_labels(),loc='upper center',ncol=3,frameon=False)
    fig.tight_layout(rect=(0,0,1,.92))
    fig.savefig('recovery_compare.png',dpi=150)

    # Единственный из 29 случаев с остаточным превышением допуска скорости.
    from disturbances import experiment
    from tuned import Controller
    fig,axes = plt.subplots(2,2,figsize=(10,6))
    for label,ctrl,color in [('Исходный',None,'#8394a7'),('Предыдущий',Controller('Tattu'),'#b44a29'),
                             ('С коррекцией',Recovery('Tattu'),'#00776b')]:
        tr,start = experiment('Tattu',.4,'push_N',20,27,ctrl)
        for ax,col,title,xlim in zip(axes.flat,[2,3,4,3],
                ['Наклон, °','Скорость, м/с','Момент на колесо, Н·м','Скорость при проверке, м/с'],
                [(0,2),(0,3),(0,.6),(2.8,3.8)]):
            ax.plot(tr[:,0]-1,tr[:,col],lw=1,color=color,label=label)
            ax.set(xlim=xlim,title=title)
            ax.grid(alpha=.22)
    axes[1,1].set_ylim(-.12,.04)
    axes[1,1].fill_between([start/200-1,3.8],-.05,.05,color='#d1eee1',zorder=-1)
    axes[0,0].legend()
    fig.supxlabel('Время от начала толчка, с')
    fig.tight_layout()
    fig.savefig('recovery_27.png',dpi=140)
