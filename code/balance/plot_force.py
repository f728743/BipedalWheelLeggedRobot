"""Два примера из парных испытаний с задержкой энкодера 10 мс."""
import matplotlib.pyplot as plt
import numpy as np
from force_pressure import Trace,experiment
from force_run import Loop,DT


def plot():
    fig,axes = plt.subplots(3,2,figsize=(11,7),sharex='col',layout='constrained')
    for ax in axes.flat:
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y',alpha=.25)
    for old,color in [(True,'#bb522d'),(False,'#006f80')]:
        ctrl = Trace(old)
        tr,_ = experiment('Tattu',.3,'pressure_N',4,2,controller=ctrl)
        t = tr[:,0]
        axes[0,0].plot(t-DT,np.array(ctrl.trace)[:,0]*1000,color=color,label='Observer' if old else 'Force')
        if not old:
            axes[1,0].plot(t-DT,np.array(ctrl.trace)[:,1],color=color)
        axes[2,0].plot(t,tr[:,2],color=color)
        loop = Loop('Tattu',backup=not old)
        tr,_ = experiment('Tattu',.2,'push_loss_ms',200,4,controller=loop)
        for ax,i in zip(axes[:,1],[4,3,2]):
            ax.plot(tr[:,0],tr[:,i],color=color,label='Удержание' if old else 'Местный LQR')
    axes[1,0].plot([.8,1,1,1.5],[0,0,4,4],'k--',lw=1,label='Заданная сила')
    axes[0,0].set_title('Давление 4 Н  ·  0,3 Н·м  ·  seed 2')
    axes[0,1].set_title('Толчок 5 Н и обрыв 200 мс  ·  0,2 Н·м  ·  seed 4')
    for ax in [*axes[0],axes[1,0]]:
        ax.legend(frameon=False,fontsize=9,loc='upper left')
    for ax in axes[:,1]:
        ax.axvspan(1,1.2,color='#ffce70',alpha=.26)
    for ax,label in zip(axes.flat,['Ошибка, мм/с','Момент, Н·м','Оценка, Н','Скорость, м/с','Угол, °','Угол, °']):
        ax.set_ylabel(label)
        ax.set_xlim(.8,1.5)
        ax.relim()
        ax.autoscale_view()
        values = np.concatenate([l.get_ydata()[(l.get_xdata()>=.8)&(l.get_xdata()<=1.5)] for l in ax.lines])
        lo,hi = min(values),max(values)
        ax.set_ylim(lo-.07*(hi-lo),hi+.31*(hi-lo))
    for ax in axes[2]:
        ax.set_xlabel('Время, с')
    fig.savefig('force.png',dpi=150)


if __name__=='__main__':
    plot()
