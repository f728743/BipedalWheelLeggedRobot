"""Возмущения при неизменном регуляторе и пяти факторах mix."""
import csv
from functools import lru_cache
from itertools import product
from multiprocessing import get_context
from margin import packs, system
from imperfections import simulate, mix, metrics, model, np

levels = dict(rest=[0], push_N=[2,5,10,15,20], pressure_N=[1,2,4,6,8],
              offset_mm=[1,3,5,10,20], slope_deg=[.5,1,2,4,6],
              outage_ms=[50,100,200,300,500], push_loss_ms=[50,100,200])
events = [(name,v) for name,values in levels.items() for v in values]
limits = [.096,.15,.2,.3,.4,.5]


@lru_cache(None)
def plant(pack, offset, incline):
    return model(packs[pack], .18, offset/1000, incline)


def experiment(pack,cap,name,v,seed,controller=None):
    m,k = system(pack)
    if name in ('offset_mm','slope_deg'):
        m = plant(pack,v if name=='offset_mm' else 0,v if name=='slope_deg' else 0)
    force = {'push_N':v,'pressure_N':v,'push_loss_ms':5}.get(name,0)
    ticks = 400 if name=='pressure_N' else 20 if force else 0
    loss = int(v/5) if name in ('outage_ms','push_loss_ms') else 0
    end = 0 if name in ('offset_mm','slope_deg','rest') else 200+max(ticks,loss)
    tr = simulate(m,k,mix,seed,cap,angle=0,force=force,ticks=ticks,outage=loss,controller=controller)
    return tr, end+600


def trial(args):
    tr,start = experiment(*args)
    return [*args,*metrics(tr,start),*np.max(abs(tr[:,[2,1,3]]),axis=0)]


if __name__ == '__main__':
    with get_context('spawn').Pool(6) as pool, open('disturbances.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('pack cap_Nm event level seed result end_s tail_deg tail_m tail_mps sat_fraction peak_deg peak_m peak_mps'.split())
        jobs = ((p,c,e,v,s) for (e,v),c,p,s in product(events,limits,packs,range(30)))
        for row in pool.imap(trial,jobs,chunksize=5):
            out.writerow(row)
            if row[4]==29:
                f.flush()
