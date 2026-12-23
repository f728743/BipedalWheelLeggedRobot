"""Проверка пар при совместных возмущениях и график худшего случая Smooth."""
import csv
from math import degrees
from balance import plt, np
from early_validation import cases, plant, simulate, system, mix, Smooth, Early


def key(r):
    return r['pack'],float(r['cap_Nm']),int(r['offset_mm']),int(r['slope_deg']),int(r['seed'])


def check_ramp():
    # Синтетические постоянные показания проверяют только выбор предела.
    for sign in (-1,1):
        for angle,rate in ((.07,.2),(.08,.2),(.09,.4),(.10,.6),(.11,.6)):
            ctrl = Early('Tattu')
            for n in range(80):
                ctrl.observe(sign*angle,0.,0.,.4)
                expected = rate if 39 <= n < 79 else .2
                assert abs(ctrl.slew-expected)<1e-10
    ctrl = Early('Tattu')
    for _ in range(40):
        ctrl.observe(.11,0.,0.,.15)
    assert ctrl.target==0 and ctrl.slew==.2 and ctrl.deferred


def verify():
    with open('smooth_validation.csv') as f:
        base = {key(r):r for r in csv.DictReader(f) if r['version']=='Smooth' and r['force_N']=='0'}
    with open('early_validation.csv') as f:
        rows = list(csv.DictReader(f))
    log = {(key(r),r['version']):r for r in rows}
    assert len(log)==len(rows)==520
    assert set(log)=={(k,v) for k in cases() for v in ('Smooth','Early')}
    failed = []
    for k in cases():
        a,b = log[k,'Smooth'],log[k,'Early']
        if k in base:
            for field in ('relative','end_s','eq_deg','estimate_end_deg','error_deg','tail_m','tail_mps'):
                assert a[field]==base[k][field]
            if a['relative']=='fail':
                assert k[2:4]==(-10,4) and float(a['tail_mps'])>.05
                failed.append(k)
        assert a['eq_deg']==b['eq_deg']
        assert b['relative']=='pass' and float(b['end_s'])==30
        assert float(b['tail_mps'])<=.05 and float(b['tail_m'])<=.1 and float(b['error_deg'])<=1
        assert float(b['peak_Nm'])<=k[1] and float(b['peak_deg'])<30
    assert len(failed)==16
    return max(failed,key=lambda k:float(log[k,'Smooth']['tail_mps']))


def plot(k):
    pack,cap,dx,slope,seed = k
    fig,axes = plt.subplots(3,2,figsize=(11,8),layout='constrained',sharex='col')
    for factory,color in ((Smooth,'#b84c17'),(Early,'#007670')):
        ctrl = factory(pack)
        angles = []

        def record(*args):
            cmd = ctrl(*args)
            angles.append(degrees(ctrl.angle))
            return cmd

        tr = simulate(plant(pack,dx,slope),system(pack)[1],mix,seed,cap,angle=0,controller=record)
        for col,data in enumerate(((angles,100*tr[:,3],tr[:,4]),
                                   (tr[:,2],100*tr[:,3],100*tr[:,1]))):
            for ax,values in zip(axes[:,col],data):
                ax.plot(tr[:,0],values,lw=1.2,color=color,label=factory.__name__)
                ax.grid(alpha=.2)
    axes[0,0].set_title('Включение компенсации')
    axes[0,1].set_title('Окно контроля с 3 с')
    axes[0,0].legend()
    for ax,label in zip(axes.flat,('Поправка, °','Наклон, °','Скорость, см/с','Скорость, см/с',
                                  'Момент, Н·м','Положение, см')):
        ax.set_ylabel(label)
    for ax,lo,hi in zip(axes[:,1],(4.5,-8,-11),(7.5,8,11)):
        ax.set_ylim(lo,hi)
        ax.axvline(3,ls=':',color='grey')
    for ax,limit in zip(axes[1:,1],(5,10)):
        ax.fill_between([3,6],-limit,limit,color='#0a8950',alpha=.09)
    axes[-1,0].set(xlim=(0,1.5),xlabel='Время, с')
    axes[-1,1].set(xlim=(2.7,6),xlabel='Время, с')
    fig.suptitle(f'{pack} · −10 мм и +4° · 0,4 Н·м · seed {seed}')
    fig.savefig('early.png',dpi=150)


if __name__ == '__main__':
    check_ramp()
    plot(verify())
