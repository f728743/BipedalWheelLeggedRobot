"""Запуск из code/balance после spi_compare.py."""
import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
with open('spi/registers.csv') as f:
    rows=list(csv.DictReader(f))
fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
for ax,series,title in zip(axes,[
    [('large_any','Крупные расхождения'),('shifts','Сдвиг на байт')],
    [('max_us','Максимум'),('mean_us','Среднее')]],
    ['Тактов из 100 000','Время чтения с проверкой, мкс']):
    for (field,label),color,dx in zip(series,['#246488','#ba571c'],[-.2,.2]):
        bars=ax.bar([i+dx for i in range(5)],[float(r[field]) for r in rows],.38,color=color,label=label)
        ax.bar_label(bars,fmt='%.0f',fontsize=9,padding=2)
    ax.set_xticks(range(5),['0,5','1','2','4','8'])
    ax.set_xlabel('Частота SPI, МГц')
    ax.set_title(title,loc='left',fontsize=11)
    ax.set_ylim(0,ax.get_ylim()[1]*1.3)
    ax.legend(loc='upper right',frameon=False,fontsize=9)
    ax.spines[['top','right']].set_visible(False)
fig.savefig('spi/compare.png',dpi=150)
