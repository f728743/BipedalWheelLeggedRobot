"""Иллюстрация прогноза при задержке и сравнение профилей скорости."""
from balance import plt, np, DT
from velocity import VelocityFilter, Settle
from speed_errors import Sensor, profiles
from plot_settle import label
from check_speed_errors import read
from reserve_pilot import simulate, plant, system, mix


def plot():
    ctrl = Settle('Molicel')
    sensor = Sensor(lambda x,p,v,w,c:v,1100,'delay_ms',10)
    estimator = VelocityFilter()
    samples = []

    def record(x,p,v,w,cap):
        raw = sensor(x,p,v,w,cap)
        estimate = estimator.update(x,raw)
        samples.append((v,raw,estimate))
        return ctrl(x,p,estimate,w,cap)

    simulate(plant('Molicel',20,0),system('Molicel')[1],mix,1100,.3,angle=0,controller=record)
    fig,axes = plt.subplots(2,2,figsize=(12,6),width_ratios=[1.25,1],layout='constrained')
    ax,bx = axes[:,0]
    spec = axes[0,1].get_subplotspec().get_gridspec()
    for panel in axes[:,1]:
        panel.remove()
    cx = fig.add_subplot(spec[:,1])
    v,raw,estimate = np.array(samples).T*100
    t = np.arange(len(v))*DT
    colors = ['#b84c17','#007670']
    ax.plot(t,v,color='#1d3043',lw=2.5,label='Модель')
    for data,color,title in zip((raw,estimate),colors,('Задержка 10 мс','Оценка')):
        ax.plot(t,data,color=color,lw=1.5,ls='--' if title=='Оценка' else '-',label=title)
        bx.plot(t,data-v,color=color,lw=1.5)
    for panel in (ax,bx):
        panel.set_xlim(0,.5)
        panel.grid(alpha=.2)
    ax.set(title='Molicel · +20 мм · 0,3 Н·м · seed 1100',ylabel='Скорость, см/с',ylim=(-3,40))
    ax.legend(ncol=3,fontsize=8,loc='upper left')
    bx.set(ylabel='Ошибка, см/с',xlabel='Время, с')
    rows = [r for r in read('velocity_errors_compare.csv') if r['group']=='all' and r['kind']!='position_m']
    y = np.arange(len(rows))
    for j,(key,color,text) in enumerate(zip(('old_pass','new_pass'),colors,('Settle','Velocity'))):
        bars = cx.barh(y+(j-.5)*.37,[int(r[key]) for r in rows],height=.34,color=color,label=text)
        cx.bar_label(bars,padding=2,fontsize=8)
    cx.set_yticks(y,[label(*p) for p in profiles])
    cx.invert_yaxis()
    cx.set(xlim=(0,137),title='Успехи из 120 · точное положение')
    cx.legend(loc='upper center',bbox_to_anchor=(.5,-.05),ncol=2)
    fig.savefig('velocity.png',dpi=150)


if __name__ == '__main__':
    plot()
