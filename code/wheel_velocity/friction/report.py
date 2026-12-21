import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from fit import BASE, inputs, replay


def parameters():
    constant, ramp, bounded = [np.loadtxt(name+'.csv', delimiter=',', skiprows=1)[:, :5]
                      for name in ('constant','ramp','bounded')]
    return np.array([BASE, constant[0], ramp[0], ramp[1], bounded[0]])


def report(trials, params):
    fig, axes = plt.subplots(2, 3, figsize=(13, 6), layout='constrained', sharex='col')
    colors = ['#8695a3', '#d08027', '#007f77']
    labels = ['База', 'Постоянное', 'По положению']
    with open('comparison.csv', 'w') as f:
        out = csv.writer(f, lineterminator='\n')
        out.writerow(['trial','model','samples','end_deg','pred_deg','rmse_deg','rmse_iq_ref_A','rmse_iq_A'])
        for col, ((name, a), title) in enumerate(zip(trials.items(),
                ['Подбор · до 2 об/мин','Проверка · до 1 об/мин','Проверка · импульс 0,06 об/с ротора'])):
            t = (a['t']-a['t'][0])*1000
            deg = 360*(a['pos']-a['pos'][0])
            x, iq = replay(a, params)
            axes[0,col].set_title(title)
            for row, (meas, model) in enumerate([(deg,x*360),(a['iq_ref'],iq)]):
                ax = axes[row,col]
                ax.plot(t, meas, 'o-', color='#172c49', ms=3, lw=1, label='USB')
                for i, label in enumerate(labels):
                    ax.plot(t, model[:,i], color=colors[i], label=label, lw=2,
                            ls=['--',':','-'][i])
                ax.grid(alpha=.2)
            axes[1,col].set_xlabel('Время от первой команды, мс')
            for i, model in enumerate(['base','constant','ramp','ramp2','bounded']):
                out.writerow([name,model,len(t),*np.round([deg[-1],360*x[-1,i],
                    np.mean((deg-360*x[:,i])**2)**.5,
                    np.mean((a['iq_ref']-iq[:,i])**2)**.5,
                    np.mean((a['iq']-iq[:,i])**2)**.5],7)])
    axes[0,0].set_ylabel('Смещение ротора, °')
    axes[1,0].set_ylabel('Задание Iq, А')
    axes[0,0].legend(fontsize=9)
    fig.savefig('comparison.png', dpi=150)


if __name__ == '__main__':
    report(inputs(), parameters())
