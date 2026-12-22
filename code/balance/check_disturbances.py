"""Проверки исходных результатов, знаков и времени начала возмущений."""
import csv
from disturbances import experiment, system, packs, plant, simulate, mix, np, metrics
from balance import mj, step

with open('margin.csv') as f:
    for row in csv.DictReader(f):
        if float(row['cap_Nm']) in (.096,.5) and row['angle_deg']=='3' and row['seed']=='0':
            tr = simulate(*system(row['pack']),mix,0,float(row['cap_Nm']))
            result = metrics(tr)
            assert result[0]==row['result']
            np.testing.assert_allclose(result[1:], [float(row[k]) for k in
                ('end_s','tail_deg','tail_m','tail_mps','sat_fraction')],equal_nan=True)

for pack,mass in packs.items():
    m,_ = system(pack)
    for model in [m,plant(pack,5,0),plant(pack,0,4)]:
        d = mj.MjData(model)
        mj.mj_forward(model,d)
        if model==m:
            np.testing.assert_allclose(d.qfrc_bias,[0,0],atol=1e-10)
            d.xfrc_applied[2,0]=5
            assert step(model,d,0)[3]>0
        elif model==plant(pack,5,0):
            np.testing.assert_allclose(d.qfrc_bias,[0,-(mass-.9)*9.81*.005],atol=1e-10)
        else:
            np.testing.assert_allclose(d.qfrc_bias,[mass*9.81*np.sin(np.deg2rad(4)),0],atol=1e-10)

    def trace(name,v):
        return experiment(pack,.3,name,v,0)[0]

    base = trace('rest',0)
    push = trace('push_N',5)
    sustained = trace('pressure_N',5)
    loss = trace('outage_ms',100)
    both = trace('push_loss_ms',100)
    for tr in (push,sustained,loss,both):
        np.testing.assert_array_equal(base[:200],tr[:200])
    np.testing.assert_array_equal(push[:220],sustained[:220])
    assert push[220,2]!=sustained[220,2]
    np.testing.assert_array_equal(loss[200:220,4],both[200:220,4])
    assert not np.array_equal(push[200:220,4],both[200:220,4])
print('OK')

# Первый такт после последнего нарушения, относительно снятия силы.
for pack in packs:
    times = []
    for seed in range(30):
        tr,_ = experiment(pack,.5,'pressure_N',4,seed)
        assert len(tr)==6000
        bad = np.any(abs(tr[:,[2,1,3]])>[1,.1,.05],axis=1)
        times.append(tr[np.flatnonzero(bad)[-1]+1,0]-3)
    print(pack, '4 Н, 0.5 Н·м', round(min(times),3), round(max(times),3))
