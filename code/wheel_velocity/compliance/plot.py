import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from analyse import run

data, rows, checks, (t,obs,pred) = run()
fig, axes = plt.subplots(2,2,figsize=(12,7.6),layout='constrained')
fig.suptitle('Левый привод  •  отклик энкодера ротора',fontsize=16)
blue, green, orange = '#28549a','#007968','#bd5014'
for ax in axes.flat:
    ax.axhline(0,color='#87929e',lw=.8)
    ax.grid(alpha=.16)
    ax.set_ylabel('Угол ротора, °')
for ax, fit, title in zip(axes[0],checks[:2],['Смещение под нагрузкой','Возврат после снятия момента']):
    x = [r['torque_mNm'] for r in rows[:8]]
    ax.plot(x,[r[fit['metric']] for r in rows[:8]],'o',color=blue,label='Break')
    ax.plot([0,9],[0,9*fit['slope']],color=green,label='Линейная оценка')
    ax.scatter(4,fit['vt_meas_deg'],color=orange,marker='D',label='VT',zorder=4)
    ax.set(title=title,xlabel='Задание момента, мН·м',ylim=(-.05,.95))
    ax.legend(loc='upper left',fontsize=9)
ax = axes[1,0]
ax.set_title('Одинаковое задание 4 мН·м')
for i,col,label in [(2,blue,'Break'),(9,orange,'VT')]:
    _,before,pulse,after = data[i]
    trace = np.r_[before[-8:],pulse,after]
    ms = (trace['t']-after['t'][0])*1000
    ax.plot(ms,trace['pos']*360-rows[i]['pre_deg'],'.-',color=col,label=label)
ax.axvline(0,color='gray',ls='--')
ax.set(xlabel='Время от снятия команды, мс',xlim=(-220,175))
ax.legend()
ax = axes[1,1]
ax.set_title('VT  •  импульс скорости 0,06 об/с ротора')
ax.plot(t,obs,'.-',color=blue,label='Энкодер')
ax.plot(t,pred,color=green,label='PI и линейная пружина')
ax.axvline(rows[-1]['duration_ms'],color='gray',ls='--',label='Нулевая скорость задана')
ax.set_xlabel('Время от начала команды, мс')
ax.legend(fontsize=9)
fig.savefig('response.png',dpi=150)
