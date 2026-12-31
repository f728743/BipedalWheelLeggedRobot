"""Геометрия, границы проверенных стартов и парные траектории MuJoCo."""
import cmath
import math
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Arc, Circle
from balance import plt
from check_knee75 import read_runs
from knee75 import pose, R_MM, D
from knee75_run import OUT, CAPS, PACKS, DT, np, trace

NAVY, TEAL, ORANGE = '#203854', '#007a70', '#b74725'


def schematic(ax):
    b, c, w = pose()
    for r, color in [(R_MM, '#c6d5df'), (74, 'white')]:
        ax.add_patch(Circle((w.real, w.imag), r, color=color))
    ax.axhline(w.imag-R_MM, color=NAVY)
    ax.axvline(w.real, color='#8d9eae', ls=':')
    for u,v,col,width in [(0,D,NAVY,7), (D,c,'#8d9eae',5), (0,b,TEAL,10), (c,w,TEAL,10)]:
        ax.plot([u.real,v.real], [u.imag,v.imag], color=col, lw=width, solid_capstyle='round')
    for pt,name,dx,dy in [(0,'A',-23,0), (D,'D',-5,13), (b,'B',14,-11),
                           (c,'C',13,0), (w,'W',-26,-8)]:
        ax.scatter(pt.real,pt.imag,s=37,color='white',edgecolor=NAVY,zorder=4)
        ax.text(pt.real+dx,pt.imag+dy,name,weight='bold',color=NAVY)
    a = math.degrees(cmath.phase(-b))
    ax.add_patch(Arc((b.real,b.imag),86,86,theta1=a,theta2=a+75,color=ORANGE,lw=2))
    ax.text(b.real-78,b.imag-8,'75°',weight='bold',color=ORANGE,fontsize=13)
    floor = w.imag-R_MM
    ax.annotate('', (-110,floor), (-110,0), arrowprops={'arrowstyle':'<->','color':NAVY})
    ax.plot([-110,0],[0,0],ls=':',color=NAVY)
    ax.text(-125,floor/2,'299,5 мм',rotation=90,ha='center',va='center',color=NAVY)
    ax.set(aspect='equal',xlim=(-146,206),ylim=(floor-10,90))
    ax.axis('off')


def overview():
    groups = read_runs()
    fig = plt.figure(figsize=(10.5,5.6),layout='constrained')
    grid = fig.add_gridspec(2,2,width_ratios=(1,1.42))
    schematic(fig.add_subplot(grid[:,0]))
    cmap = LinearSegmentedColormap.from_list('scores',['#f6d6c6','#fbf3dd',TEAL])
    for i,pack in enumerate(PACKS):
        ax = fig.add_subplot(grid[i,1])
        def score(angle,cap):
            rows = groups[pack,'nominal','new','raw',0,cap,'start_deg',angle]
            return sum(r['result']=='pass' for r in rows)
        scores = np.array([[score(a,c) for c in CAPS] for a in (3,5,10)])
        ax.imshow(scores,cmap=cmap,vmin=0,vmax=20,aspect='auto')
        for (r,c),value in np.ndenumerate(scores):
            ax.text(c,r,str(value),ha='center',va='center',weight='bold',
                    color='white' if value>15 else NAVY,fontsize=13)
        ax.set_yticks(range(3),['±3°','±5°','±10°'])
        ax.set_xticks(range(len(CAPS)),[str(c).replace('.',',') for c in CAPS])
        ax.set_title(pack,loc='left',weight='bold',color=NAVY)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,pad=7)
    ax.set_xlabel('Предел момента на колесо, Н·м')
    fig.suptitle('Колено 75°   /   Успешные старты из 20 при каждом пределе',weight='bold',fontsize=15)
    fig.supxlabel('MuJoCo   ·   200 Гц   ·   30 с   ·   без дополнительной задержки IMU',fontsize=10,color=NAVY)
    fig.savefig(OUT/'starts.png',dpi=145)
    plt.close(fig)


def trajectories():
    fig, grid = plt.subplots(3,2,figsize=(11,6.6),layout='constrained',sharex='col')
    for axes, event, level, title, stop in [
        (grid[:,0],'start_deg',5,'Старт с +5°',3.5),
        (grid[:,1],'pressure_N',4,'Давление 4 Н с 1 до 3 с',6.5)]:
        axes[0].set_title(title,loc='left',weight='bold')
        for pack,color in zip(PACKS,(TEAL,ORANGE)):
            tr, _, cmd, _ = trace((pack,'nominal','new','raw',0,.3,event,level,3601))
            if abs(tr[-1,2]) >= 30:
                axes[0].scatter(tr[-1,0],tr[-1,2],color=ORANGE,zorder=4)
                axes[0].annotate('Отсечка 30°', tr[-1,[0,2]], xytext=(10,5), textcoords='offset points')
            for ax,col in zip(axes,(2,3)):
                ax.plot(tr[:,0],tr[:,col],color=color,lw=1.6,label=pack)
            axes[2].plot(np.arange(len(cmd))*DT,cmd,color=color,lw=.8,alpha=.84)
        for limit in (-.3,.3):
            axes[2].axhline(limit,ls='--',color=NAVY,lw=.9)
        for ax,text in zip(axes,['Наклон, °','Скорость, м/с','Команда, Н·м']):
            ax.set(xlim=(0,stop), ylabel=text)
            if event == 'pressure_N':
                ax.axvspan(1,3,color=NAVY,alpha=.06)
            ax.grid(color='#e5ebef')
            ax.spines[['top','right']].set_visible(False)
        axes[-1].set_xlabel('Время, с')
    grid[0,0].legend(frameon=False)
    fig.suptitle('Колено 75°   /   0,3 Н·м на колесо   /   seed 3601',weight='bold',fontsize=15)
    fig.savefig(OUT/'traces.png',dpi=130)
    plt.close(fig)


if __name__ == '__main__':
    overview()
    trajectories()
