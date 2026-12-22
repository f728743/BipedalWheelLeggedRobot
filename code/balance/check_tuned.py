"""Сверка записей с повторным запуском обеих версий и график траекторий."""
from compare import read, levels, np, plt
from disturbances import experiment, metrics, packs
from tuned import Controller

old = read('disturbances.csv')
new = read('tuned.csv')
for pack in packs:
    for event,values in levels.items():
        args = (pack,.3,event,values[-1],0)
        for log,ctrl in [(old,None),(new,Controller(pack))]:
            tr,start = experiment(*args,controller=ctrl)
            row = log[args]
            result = metrics(tr,start)
            assert result[0]==row['result']
            np.testing.assert_allclose(result[1:],[float(row[name]) for name in
                ('end_s','tail_deg','tail_m','tail_mps','sat_fraction')],equal_nan=True)
            assert np.max(abs(tr[:,4]))<=.3

fig,axes = plt.subplots(2,2,figsize=(10,6))
for col,(event,value,cap,title) in enumerate([
        ('pressure_N',4,.5,'Давление 4 Н в течение 2 с'),
        ('offset_mm',3,.3,'Смещение центра масс на 3 мм')]):
    for label,ctrl,color in [('Исходный',None,'#9b4b28'),('Новый',Controller('Tattu'),'#007867')]:
        tr,start = experiment('Tattu',cap,event,value,0,ctrl)
        for ax,j,scale,ylabel in zip(axes[:,col],[1,2],[100,1],['Положение, см','Наклон, °']):
            ax.plot(tr[:,0],tr[:,j]*scale,label=label,color=color,lw=1)
            ax.set(xlim=(0,12),ylabel=ylabel)
            ax.grid(alpha=.2)
    axes[0,col].set_title(title)
    axes[1,col].set_xlabel('Время, с')
    axes[1,col].fill_between([start/200,12],-1,1,color='#d4e5e6',zorder=-1)
axes[0,0].legend()
fig.suptitle('Tattu • seed 0 • слева 0,5 Н·м, справа 0,3 Н·м')
fig.tight_layout()
fig.savefig('tuned_traces.png',dpi=140)
