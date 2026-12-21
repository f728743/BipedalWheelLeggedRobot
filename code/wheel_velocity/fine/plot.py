import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

a=np.loadtxt('summary.csv',delimiter=',',skiprows=1).reshape(3,8,17,-1)[0,:,1:]
fig,axes=plt.subplots(1,3,figsize=(12,4.4))
for ax,col,title in zip(axes,[5,7,11],['Рывок на окне 5 мс, м/с³','Скорость контакта, мм/с','Пропущенные реверсы, %']):
    for c,color,label in [(0,'#37865e','Плавная остановка'),(2,'#345eac','Резкая, I = 6 мН·м'),
                          (5,'#c05626','2 Гц'),(7,'#903574','5 Гц')]:
        if col==11 and c<4:
            continue
        ax.plot(a[c,:,2],a[c,:,col],color=color,label=label,lw=2,marker='o',ms=3)
    ax.set(title=title,xlabel='Постоянная затухания, мс',xticks=[5,8,11,14,17,20])
    ax.grid(alpha=.2)
    ax.spines[['right','top']].set_visible(False)
fig.suptitle('Модель колеса   /   пики P95 и реверсы с паузой 10 мс',fontsize=15)
fig.subplots_adjust(left=.06,right=.98,bottom=.26,top=.79,wspace=.27)
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=4,frameon=False)
fig.savefig('fine.png',dpi=150)
