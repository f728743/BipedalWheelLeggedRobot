"""Два парных примера при 10 мс. Команда и достижение предела до модели привода."""
from balance import DT, np, plt
from disturbances import experiment
from imu_age import Timed
from reserve_run import simulate_trace


def plot():
    fig, grid = plt.subplots(3, 2, figsize=(11, 7.4), sharex='col', layout='constrained')
    gray, teal, amber = '#59677d', '#007a73', '#c86126'
    for axes, cap, event, force, seed, end, stop, title in [
        (grid[:, 0], .2, 'push_N', 15, 15, 1.1, 4.5, 'Толчок 15 Н, 100 мс  ·  seed 15'),
        (grid[:, 1], .3, 'pressure_N', 4, 3400, 3., 4.2, 'Давление 4 Н, 2 с  ·  seed 3400'),
    ]:
        def scenario(loop):
            return experiment('Tattu', cap, event, force, seed, controller=loop)

        axes[0].set_title(title, loc='left', weight='bold', fontsize=12)
        for mode, color, label in [('raw', gray, 'Без прогноза'), ('dual', teal, 'С прогнозом')]:
            _, tr, _, cmd = simulate_trace(lambda p: Timed(p, 2, mode), 'Tattu', scenario)
            cutoff = (mode == 'raw') == (event == 'push_N')
            assert (abs(tr[-1, 2]) >= 30) == cutoff
            for ax, col in zip(axes, (2, 3)):
                ax.plot(tr[:, 0], tr[:, col], color=color, label=label, lw=1.6)
            if len(tr) < 6000:
                axes[0].scatter(*tr[-1, [0, 2]], color=amber, zorder=5)
            t = np.arange(len(cmd))*DT
            axes[2].plot(t, cmd, color=color, lw=.8, alpha=.85)
            if seed == 3400:
                count = sum(u == -cap for u in cmd[600:755])
                assert count == (151 if mode == 'dual' else 109)
        for y in (-cap, cap):
            axes[2].axhline(y, ls='--', color=amber, lw=1)
        for ax, ylabel in zip(axes, ('Наклон, °', 'Скорость, м/с', 'Команда, Н·м')):
            ax.set(xlim=(.9, stop), ylabel=ylabel)
            ax.axvspan(1, end, color=amber, alpha=.08)
            ax.grid(color='#e5ebef')
            ax.spines[['top', 'right']].set_visible(False)
        axes[2].set_xlabel('Время, с')
    grid[0, 0].legend(frameon=False, loc='lower right')
    fig.suptitle('MuJoCo  ·  Tattu  ·  задержка IMU 10 мс', fontsize=15, weight='bold')
    fig.savefig('imu_age.png', dpi=125)
    plt.close(fig)


if __name__ == '__main__':
    plot()
