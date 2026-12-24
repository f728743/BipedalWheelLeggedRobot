"""Полные пары условий, совместимость эталона и отделение вклада приёмника."""
from collections import defaultdict
import csv
from compare import read,events,limits,packs
from settle_compare import summary,passed,run,losses
from force_pilot import losses as outages
from force_run import Loop,exact
from encoder_grid import controller,Observer
from functools import partial


def check(log,k,factory):
    row = run(k,factory)
    assert list(log[k].values())[5:]==list(map(str,row[5:])),(factory,k)


def grids():
    files = 'observer force_exact encoder_observer force_hold force_encoder'.split()
    logs = {file:read(file+'.csv') for file in files}
    expected = {(p,c,e,z,s) for p in packs for c in limits for e,z in events for s in range(30)}
    assert len(expected)==10440 and all(log.keys()==expected for log in logs.values())
    groups = defaultdict(list)
    for k,row in logs['observer'].items():
        p,c,e,z,s = k
        for tag in ('all',p,e,f'{e} {z}',f'{p} {c} {e} {z}'):
            groups[tag].append(k)
        assert all(log[k]['eq_deg']==row['eq_deg'] for log in logs.values())
        if passed(row):
            groups['original_pass'].append(k)
        if e in ('outage_ms','push_loss_ms'):
            groups['link'].append(k)
        else:
            assert logs['force_exact'][k]==row
            assert logs['force_hold'][k]==logs['force_encoder'][k]
        if c==.3 and s==0 and p=='Tattu':
            for name,factory in zip(files,(Observer,exact,controller(Observer),partial(Loop,backup=False),Loop)):
                check(logs[name],k,factory)
    groups['lost74'] = outages()
    groups['lost12'] = losses()
    with open('diagnosis.csv') as f:
        groups['push29'] = [(r['pack'],float(r['cap']),'push_N',float(r['force']),int(r['seed']))
                            for r in csv.DictReader(f)]
    assert len(groups['original_pass'])==7778
    assert all(passed(logs['force_exact'][k]) for k in groups['original_pass'])
    assert all(passed(logs['force_encoder'][k]) for k in groups['lost74'])
    with open('force_compare.csv','w',newline='') as f:
        out = csv.writer(f,lineterminator='\n')
        out.writerow('reference version group trials old_pass new_pass gained lost old_cut new_cut avoided added old_relative new_relative relative_gained relative_lost'.split())
        for a,b in [('observer','force_exact'),('encoder_observer','force_encoder'),
                    ('encoder_observer','force_hold'),('force_hold','force_encoder'),
                    ('observer','force_encoder'),('force_exact','force_encoder')]:
            for tag,keys in groups.items():
                pairs = [(logs[a][k],logs[b][k]) for k in keys]
                row = [a,b,tag,*summary(pairs)[:13]]
                out.writerow(row)
                if tag in ('all','link','lost74'):
                    print(*row)


if __name__=='__main__':
    grids()
