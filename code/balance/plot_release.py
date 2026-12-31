"""Два запуска Tattu с общей шкалой времени от снятия давления."""
import csv
from balance import plt, np, DT
from release import ROOT, CAP


def plot():
    with (ROOT/'traces.csv').open() as f:
        rows = [r for r in csv.DictReader(f) if r['pack']=='Tattu' and r['mode']=='base']
    fig, grid = plt.subplots(2, 2, layout='constrained', figsize=(11,6.6))
    torque, estimate, rate, tilt = grid.flat
    for seed, color, label in [('3600','#00776d','Восстановление'),('3601','#bd4825','Отсечка')]:
        def series(col):
            return np.array([float(r[col]) for r in rows if r['seed']==seed])
        t = (series('tick')-600)*DT*1000
        torque.step(t, -series('applied_Nm'), where='post', color=color, lw=1.5)
        torque.plot(t[t>=0], -series('neutral_Nm')[t>=0], color=color, ls='--', lw=1.3)
        estimate.plot(t, series('force_hat_N'),color=color)
        rate.plot(t, series('rate_dps'),color=color)
        tilt.plot(t, series('angle_deg'),color=color,label=f'{label} · {seed}')
    torque.axhline(CAP,ls=':',color='#333c4b')
    estimate.step([-50,0,120],[4,0,0],where='post',color='#333c4b',ls='--')
    estimate.axhline(1.4,color='#333c4b',ls=':')
    rate.axhline(0,color='#333c4b',ls=':')
    tilt.legend(loc='lower left',frameon=False,fontsize=9)
    for ax, title, ylabel, xlim, ylim in [
        (torque,'Момент на колесо против падения','Н·м',(-25,200),(.16,.315)),
        (estimate,'Оценка силы наблюдателем','Н',(-50,120),(-1.5,6)),
        (rate,'Скорость наклона корпуса','°/с',(-25,200),(-9,6)),
        (tilt,'Тангаж до срабатывания защиты','°',(-25,600),(-32,-7))]:
        ax.axvline(0, color='#6b7b90', lw=1)
        ax.set(xlim=xlim,ylim=ylim,ylabel=ylabel,xlabel='От снятия силы, мс')
        ax.set_title(title,loc='left',fontsize=12,weight='bold')
        ax.spines[['top','right']].set_visible(False)
        ax.grid(color='#e5ebef')
    fig.suptitle('Tattu   /   75°   /   4 Н в течение 2 с   /   MuJoCo',weight='bold',fontsize=15)
    fig.supxlabel('Штриховые линии показывают момент для нулевого углового ускорения и заданную силу',
                  fontsize=10)
    fig.savefig(ROOT/'release.png',dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    plot()
