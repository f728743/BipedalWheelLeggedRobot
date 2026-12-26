"""Локальный пример сдвига, сравнение угла и момента, статистика за всю серию."""
from stream_stats import decode,replay,shifts,np,Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot(rows):
    out=replay(rows)
    i=next(n for n,*_ in shifts(rows) if n>450 and abs(out[n,0]-out[n,1])>.5)
    begin,end=i-35,i+100
    t=np.arange(begin,end)/200.
    fig,axes=plt.subplots(2,2,figsize=(12,6.8),layout='constrained')
    colors=['#b44329','#3863ad','#00765c']
    names=['Первое чтение','С проверкой','С проверкой и фильтром']
    for k,color in enumerate(colors):
        a=np.degrees(out[begin:end,k])
        if k:
            axes[0,1].plot(t,a,color=color,lw=1.5)
        axes[0,0].plot(t,a,color=color,lw=1.3,label=names[k])
        axes[1,0].plot(t,1000*out[begin:end,k+4],color=color,lw=1.4)
        u=out[400:,k+4].reshape(-1,200)
        axes[1,1].plot(np.arange(len(u))+2,1000*np.sqrt((u*u).mean(1)),color=color,lw=1,alpha=.88)
    for ax,title in zip(axes.flat,[
            f'Угол при сдвиге байта на такте {i}, °','Угол после проверки, °',
            'Расчётная команда на колесо, мН·м','Среднеквадратичная команда за секунду, мН·м']):
        ax.set_title(title,loc='left',fontsize=11)
        ax.set_xlabel('Время, с')
        ax.spines[['top','right']].set_visible(False)
        ax.grid(axis='y',alpha=.2)
    axes[0,0].legend(frameon=False,fontsize=9,loc='center right')
    fig.suptitle('ICM42688  ·  200 Гц  ·  приводы отключены',fontsize=15)
    fig.savefig('stream.png',dpi=150)


if __name__=='__main__':
    plot(decode(Path('stream.bin').read_bytes()))
