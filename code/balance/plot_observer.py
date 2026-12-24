"""Ошибка наблюдения и успехи на совместно задержанных пакетах."""
from balance import plt, np, DT
from check_observer import read
from encoder import Packet, Observer, Velocity
from reserve_pilot import simulate, plant, system, mix


def plot():
    rows = [r for r in read('observer_joint_compare.csv') if r['mode']=='joint' and r['group']=='all']
    fig,axes = plt.subplots(2,2,figsize=(12,7),layout='constrained')
    styles = [(Velocity,'#b84c17','old_pass'),(Observer,'#007670','new_pass')]
    for factory,color,field in styles:
        packet = Packet('Molicel',.0001,2,factory)
        error = []

        def record(x,p,v,w,cap):
            before = packet.error
            cmd = packet(x,p,v,w,cap)
            error.append(np.sqrt(max(0,packet.error-before))*1000)
            return cmd

        simulate(plant('Molicel',20,0),system('Molicel')[1],mix,1100,.3,angle=0,controller=record)
        axes[0,0].plot(np.arange(len(error))*DT,error,color=color,label=factory.__name__,lw=1.1)
        for ax,step in zip(axes[:,1],sorted({float(r['step_m']) for r in rows})):
            g = [r for r in rows if float(r['step_m'])==step]
            x = np.arange(len(g))
            bars = ax.bar(x+(-.19 if factory is Velocity else .19),[int(r[field]) for r in g],
                          width=.36,color=color,label=factory.__name__)
            ax.bar_label(bars,padding=2,fontsize=9)
            ax.set_xticks(x,[r['delay_ms'] for r in g])
            ax.set(title=f'Шаг {step*1000:.3f} мм'.replace('.',','),ylim=(0,140),
                   ylabel='Успехи из 120',xlabel='Общая задержка, мс')
    axes[0,0].set(xlim=(0,.7),title='Molicel · +20 мм · 0,3 Н·м · seed 1100',
                  xlabel='Время, с',ylabel='Модуль ошибки, мм/с')
    axes[0,0].legend()
    axes[0,0].grid(alpha=.2)
    ax = axes[1,0]
    g = [r for r in rows if float(r['step_m'])==.0001]
    for field,color,label in [('old_rmse',styles[0][1],'Velocity'),('new_rmse',styles[1][1],'Observer')]:
        ax.plot([int(r['delay_ms']) for r in g],[float(r[field])*1000 for r in g],
                'o-',color=color,label=label)
    ax.set(title='Шаг 0,1 мм · все 120 пар на уровень',ylabel='RMSE, мм/с',xticks=[0,5,10,20],
           xlabel='Общая задержка, мс',ylim=(0,None))
    ax.grid(alpha=.2)
    ax.legend()
    fig.suptitle('Общий энкодер · на графике ошибки во времени шаг 0,1 мм и задержка 10 мс')
    fig.savefig('observer.png',dpi=150)


if __name__ == '__main__':
    plot()
