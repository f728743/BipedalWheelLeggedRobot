"""Два парных сравнения по вертикали и по расчётному равновесию."""
import csv
from collections import defaultdict
from compare import read, stats, events, limits, packs, np, plt
from adaptive_compare import relative
from adaptive_run import experiment, equilibrium, Adaptive, Recovery
from smooth_pilot import losses
from smooth_run import run, Smooth


def summarize(ref, keys, baseline, adaptive, smooth):
    pairs = [(baseline[k],smooth[k]) for k in keys]
    before = [relative(baseline[k],adaptive[k]['old_error_deg' if ref=='Recovery' else 'error_deg'])
              for k in keys]
    after = [relative(smooth[k],smooth[k]['error_deg']) for k in keys]
    return [*stats(pairs),sum(before),sum(after),
            sum(y and not x for x,y in zip(before,after)),
            sum(x and not y for x,y in zip(before,after))]


def compare():
    recovery,adaptive,smooth = [read(name+'.csv') for name in ('recovery','adaptive','smooth')]
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and recovery.keys()==adaptive.keys()==smooth.keys()==expected
    groups = defaultdict(list)
    for k,row in smooth.items():
        p,c,e,z,s = k
        for tag in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[tag].append(k)
        assert row['eq_deg']==adaptive[k]['eq_deg']
        if e not in ('offset_mm','slope_deg'):
            assert all(row[field]==adaptive[k][field] for field in row), k
        if c==.15 and s==1:
            check = run(k)
            assert row['result']==check[5]
            np.testing.assert_allclose(list(map(float,list(row.values())[6:])),
                                       check[6:],equal_nan=True)
    groups['lost12'] = losses()
    with open('diagnosis.csv') as f:
        groups['push29'] = [(r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed']))
                            for r in csv.DictReader(f)]
    assert len(set(groups['push29']))==29
    assert all(smooth[k]['result']!='cutoff' for k in groups['push29'])
    assert all(relative(smooth[k],smooth[k]['error_deg']) for k in groups['lost12'])
    with open('smooth_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('reference group trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost'.split())
        for ref,baseline in [('Recovery',recovery),('Adaptive',adaptive)]:
            for tag,keys in groups.items():
                row = [ref,tag,*summarize(ref,keys,baseline,adaptive,smooth)]
                out.writerow(row)
                if tag in ('all','lost12','slope_deg','offset_mm'):
                    print(*row)
    with open('smooth_pilot.csv') as f:
        pilot = list(csv.DictReader(f))
    for tau,log in [(0,adaptive),(6,smooth)]:
        rows = [r for r in pilot if float(r['tau_s'])==tau]
        assert len(rows)==12
        for r in rows:
            k = r['pack'],float(r['cap_Nm']),r['event'],float(r['level']),int(r['seed'])
            assert k in groups['lost12']
            for name in ('error_deg','tail_m','tail_mps','peak_deg'):
                assert float(r[name])==float(log[k][name])


def plot():
    baseline = read("adaptive.csv")
    k = max(losses(),key=lambda key:float(baseline[key]['tail_mps']))
    eq = equilibrium(k[0],0,k[3])
    fig,axes = plt.subplots(4,1,figsize=(10,9),layout='constrained',sharex=True)
    for factory,color in ((Recovery,'#687384'),(Adaptive,'#c24a16'),(Smooth,'#007670')):
        ctrl = factory(k[0])
        angles = []

        def record(*args):
            cmd = ctrl(*args)
            angles.append(np.degrees(getattr(ctrl,'angle',0)))
            return cmd

        tr,_ = experiment(*k,controller=record)
        for ax,data in zip(axes,(angles,tr[:,2]-eq,tr[:,1]*100,tr[:,3]*100)):
            ax.plot(tr[:,0],data,color=color,lw=1.3,label=factory.__name__)
    axes[0].axhline(eq,ls=':',color='black',label='Равновесие')
    axes[0].legend(ncol=4,fontsize=9,loc='lower right')
    for ax,label,limit in zip(axes,['Поправка, °','Ошибка, °','Положение, см','Скорость, см/с'],[0,1,10,5]):
        ax.set(xlim=(0,15),ylabel=label)
        ax.axvline(3,color='#44505a',ls=':')
        ax.grid(alpha=.2)
        if limit:
            ax.fill_between([3,15],-limit,limit,color='#097951',alpha=.07)
    axes[-1].set_xlabel('Время, с')
    fig.suptitle(f'Molicel · уклон +2° · 0,15 Н·м · seed {k[-1]} · контроль с 3 с')
    fig.savefig('smooth.png',dpi=150)


if __name__ == '__main__':
    compare()
    plot()
