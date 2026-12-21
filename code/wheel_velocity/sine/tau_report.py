import csv
import numpy as np
from report import metrics


def load_tau():
    return np.genfromtxt('tau/raw.csv', names=True, delimiter=',')


def summarize(a):
    for play in np.unique(a['play_min']):
        group = a[a['play_min'] == play]
        for tau in np.unique(group['tau_ms']):
            runs = group[group['tau_ms'] == tau]
            for rpm in (1, 2, 3):
                speed = runs[runs['rpm'] == rpm]
                for hz in np.unique(speed['hz']):
                    b = speed[speed['hz'] == hz]
                    passed = (b['gain'] >= .707) & (abs(b['lag']) <= 45)
                    yield dict(play_min=play, tau_ms=tau, passed=passed.sum(), **metrics(b))


def plot(rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.5), layout='constrained')
    fig.suptitle('Модель левого колеса  •  ±2 об/мин, 2 Гц', fontsize=16)
    panels = [('gain', 'Амплитуда отклика / задание', .707),
              ('lag', 'Отставание, °', 45),
              ('passed', 'Оба ориентира выполнены, из 76', None),
              ('energy_95', 'Потери при контактах P95, мкДж/цикл', None)]
    for ax, (key, title, limit) in zip(axes.flat, panels):
        for play, color in zip((5, 15, 30), ('#007e77', '#2856ab', '#bc5019')):
            series = [r for r in rows if r['rpm'] == r['hz'] == 2 and r['play_min'] == play]
            labels = [f"{r['tau_ms']:g}" if r['tau_ms'] else 'PI' for r in series]
            y = [r[key] for r in series]
            ax.scatter([0], y[:1], marker='D', color=color)
            ax.plot(range(1, len(y)), y[1:], 'o-', ms=4, color=color, label=f'{play}′')
        if limit:
            ax.axhline(limit, color='#606570', ls='--', lw=1)
        ax.set_xticks(range(len(labels)), labels, rotation=35)
        ax.set_title(title)
        ax.grid(axis='y', alpha=.2)
    axes[0, 0].legend(title='Люфт', ncol=3, fontsize=8)
    fig.supxlabel('Обычный PI  /  τ, мс (категории)')
    fig.savefig('tau/response.png', dpi=150)


if __name__ == '__main__':
    a = load_tau()
    rows = list(summarize(a))
    # Keep individual outcomes for the reference operating point.
    point = a[(a['play_min'] == 15) & (a['hz'] == 2) & (a['rpm'] == 2)]
    with open('tau/point.csv', 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow([*a.dtype.names, 'passed'])
        for r in point:
            writer.writerow([*r, int(r['gain'] >= .707 and abs(r['lag']) <= 45)])
    with open('tau/summary.csv', 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(float(v), 7) for k, v in row.items()})
    plot(rows)
