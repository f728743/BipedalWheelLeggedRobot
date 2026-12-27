"""Проверка формы пика и спектра двух каналов за одну секунду."""
from pathlib import Path
import numpy as np
from cycle_stats import load, ZERO
import matplotlib.pyplot as plt

rows = load(Path('cycle/run.bin').read_bytes())
gx = (rows[:, 3] - rows[:ZERO, 3].mean()) * (250/32768)
peak = ZERO + np.argmax(abs(gx[ZERO:]))
print('Такт, пик X, соседи', peak, gx[peak], gx[peak-2:peak+3])
t = np.arange(-100, 100)*5
window = slice(peak-100, peak+100)
if len(gx[window]) != len(t):
    raise ValueError('Нужно полное окно вокруг пика')

fig, axes = plt.subplots(2, 1, figsize=(10, 5), sharex=True, layout='constrained')
fig.suptitle(f'ICM42688P по I²C   ·   200 Гц   ·   пик на такте {peak:,}'.replace(',', ' '),
             fontweight='bold', fontsize=15)
for ax, values, label, color in zip(axes, (gx, rows[:, 2]/8192),
                                    ('Гироскоп X, °/с', 'Ускорение Z, g'),
                                    ('#075985', '#ac4110')):
    v = values[window]
    spectrum = abs(np.fft.rfft((v-v.mean()) * np.hanning(len(v))))
    hz = spectrum[1:].argmax()+1
    print(label, 'максимум спектра, Гц', hz)
    ax.plot(t, v, '.-', lw=1.5, color=color, markersize=3)
    ax.set_ylabel(label)
    ax.set_xlim(-500, 500)
    ax.set_xticks(np.arange(-500, 501, 100))
    ax.grid(color='#e1e7eb')
    ax.axvline(0, color='#334155', ls='--', lw=1)
    ax.spines[['top', 'right']].set_visible(False)
    ax.set_title(f'Максимум спектра   {hz} Гц', loc='right', fontsize=10)
axes[-1].set_xlabel('Время относительно пика, мс')
fig.savefig('cycle/peak.png', dpi=140)
