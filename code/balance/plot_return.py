"""Возврат после толчка и зависимость успехов от задержки IMU."""
import csv
from balance import plt
from disturbances import experiment
from force_run import Loop
from return_gate import Gated
from return_trials import losses
from reserve_run import read


def plot():
    old, new = read('force_encoder.csv'), read('return_gate.csv')
    keys = losses()
    worst = max(keys, key=lambda k: float(old[k]['tail_mps']))
    fig, grid = plt.subplots(2, 2, figsize=(11, 6.6), layout='constrained')
    gray, teal, orange = '#536881', '#00766f', '#c25a20'
    speed, points, tilt, delay = grid.flat
    for factory, name, color in [(Loop, 'Исходный', gray), (Gated, 'По оценке силы', teal)]:
        tr, start = experiment(*worst, controller=factory(worst[0]))
        for ax, col, scale in [(speed, 3, 1000), (tilt, 2, 1)]:
            ax.plot(tr[:, 0], tr[:, col]*scale, lw=1.5, color=color, label=name)
    speed.set(xlim=(3.8, 4.7), ylim=(-72, 0), xlabel='Время, с', ylabel='Скорость, мм/с')
    speed.axvspan(start/200, 4.7, color=teal, alpha=.06)
    speed.axvline(start/200, color='#85939f', ls=':')
    speed.axhline(-50, color=orange, ls='--', lw=1)
    speed.legend(frameon=False, loc='upper left', fontsize=9)
    tilt.set(xlim=(.9, 5), xlabel='Время, с', ylabel='Наклон, °')
    tilt.axvspan(1, 1.1, color=orange, alpha=.14)
    tilt.axvline(start/200, color='#85939f', ls=':')
    for i, k in enumerate(keys):
        a,b = (1000*float(log[k]['tail_mps']) for log in (old,new))
        points.plot([i,i], [a,b], color='#bdc9d4', lw=2)
        points.scatter(i, a, color=gray, s=34, zorder=3)
        points.scatter(i, b, color=teal, s=34, zorder=3)
    points.axhline(50, color=orange, ls='--', lw=1)
    points.set(xticks=range(7), xticklabels=[f'{k[1]:.1f} / {k[-1]}' for k in keys],
               xlabel='Предел на колесо, Н·м / seed', ylabel='Макс. |скорость|, мм/с', ylim=(38,54))
    with open('return_delay_summary.csv') as f:
        rows = list(csv.DictReader(f))
    for mode, name, color in [('local', 'Только резерв', teal), ('both', 'Оба регулятора', gray)]:
        values = [int(r['pass']) for r in rows if r['event']=='push_loss_ms' and r['imu']==mode]
        delay.plot(range(0,21,5), values, color=color, label=name, marker='o')
    delay.set(xticks=range(0,21,5), xlabel='Дополнительная задержка IMU, мс',
              ylabel='Успехов из 60', ylim=(-3,64))
    delay.legend(frameon=False, fontsize=9, loc='lower left')
    for ax, title in zip(grid.flat, ['Начало зачёта в 4,1 с', 'Семь прежних превышений',
                                    'Tattu, толчок 15 Н, предел 0,2 Н·м, seed 15',
                                    'Толчок 5 Н и обрыв команд на 200 мс']):
        ax.set_title(title, fontsize=11, loc='left', weight='bold')
        ax.spines[['top','right']].set_visible(False)
        ax.grid(color='#e5ebef')
        ax.set_axisbelow(True)
    fig.suptitle('MuJoCo  ·  возврат после толчка на фиксированной высоте', weight='bold', fontsize=15)
    fig.savefig('return.png', dpi=140)
    plt.close(fig)


if __name__ == '__main__':
    plot()
