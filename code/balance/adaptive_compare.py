"""Сверка пар и двух критериев без подмены вертикали оценкой регулятора."""
import csv
from collections import defaultdict
from compare import read, stats, events, limits, packs, np, plt
from adaptive_run import run, equilibrium, Adaptive, Recovery, experiment
from replay import trial


def relative(row, error):
    return (row['result'] != 'cutoff' and float(error) <= 1
            and float(row['tail_m']) <= .1 and float(row['tail_mps']) <= .05)


def compare():
    old, new = read('recovery.csv'), read('adaptive.csv')
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected) == 10440 and old.keys() == new.keys() == expected
    groups = defaultdict(list)
    for k,a in old.items():
        p,c,e,z,s = k
        b = new[k]
        if e not in ('offset_mm','slope_deg'):
            assert all(a[name] == b[name] for name in a), k
        for group in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[group].append((a,b))
        if c == .3 and s == 0:
            for row,values in ((a,trial(k,Recovery)),(b,run(k))):
                assert row['result'] == values[5]
                if values[-1] is None:
                    values[-1] = float(a["tail_deg"])
                np.testing.assert_allclose(list(map(float,list(row.values())[6:])),
                                           values[6:],equal_nan=True)
    with open('diagnosis.csv') as f:
        keys = [(r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed']))
                for r in csv.DictReader(f)]
        assert len(set(keys)) == 29 and all(new[k]['result'] != 'cutoff' for k in keys)
    with open('adaptive_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('group trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost'.split())
        for name,pairs in groups.items():
            flags = [(relative(a,b['old_error_deg']),relative(b,b['error_deg'])) for a,b in pairs]
            row = [name,*stats(pairs),sum(x for x,y in flags),sum(y for x,y in flags),
                   sum(y and not x for x,y in flags),sum(x and not y for x,y in flags)]
            out.writerow(row)
            if name in ('all','offset_mm','slope_deg'):
                print(*row)


def traces():
    fig,axes = plt.subplots(4,2,figsize=(11,8),sharex=True,layout='constrained')
    for col,(dx,slope,title) in enumerate([(10,0,'Центр масс +10 мм'),(0,4,'Уклон +4°')]):
        ax = axes[:,col]
        eq = equilibrium('Tattu',dx,slope)
        ax[0].set_title(title)
        for factory,color in ((Recovery,'#b55124'),(Adaptive,'#007670')):
            ctrl = factory('Tattu')
            angles = []

            def record(*args):
                cmd = ctrl(*args)
                angles.append(np.degrees(getattr(ctrl,'angle',0)))
                return cmd

            tr,_ = experiment('Tattu',.4,'offset_mm' if dx else 'slope_deg',dx or slope,0,record)
            for panel,data in zip(ax,(tr[:,2],100*tr[:,1],100*tr[:,3],tr[:,4])):
                panel.plot(tr[:,0],data,color=color,lw=1,label=factory.__name__)
        ax[0].plot(tr[:,0],angles,'--',color='#46459a',label='Оценка')
        ax[0].axhline(eq,ls=':',color='black',label='Расчёт')
        for panel,label in zip(ax,['Угол, °','Положение, см','Скорость, см/с','Момент, Н·м']):
            panel.set(xlim=(0,6),ylabel=label)
            panel.axvline(3,color='grey',ls=':')
            panel.grid(alpha=.2)
        ax[-1].set_xlabel('Время, с')
    axes[0,0].legend(ncol=2,fontsize=8)
    fig.suptitle('MuJoCo · Tattu · 0,4 Н·м на колесо · seed 0')
    fig.savefig('adaptive.png',dpi=150)


if __name__ == '__main__':
    compare()
    traces()
