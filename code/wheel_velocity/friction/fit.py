from itertools import product
import numpy as np

HZ = 8000
BASE = (.0002, 8, 2.5, 0, 0)
NAMES = ('Slow','One','VT')


def inputs():
    a = np.genfromtxt('inputs.csv', names=True, delimiter=',', dtype=None, encoding='utf8')
    return {name: a[a['trial'] == name] for name in NAMES}


def grid():
    # J, static, sliding, extra resistance in mNm, centre in rotor turns.
    for j, st, sl in product([.000025,.00005,.0001,.0002,.00035,.0005,.0008,.0012,.002],
                             range(1, 13), np.arange(.5, 12, 1)):
        if sl > st:
            continue
        yield j, st, sl, 0, 0
        for extra, centre in product(range(2, 13, 2), [-.156,-.152,-.148,-.144,-.140]):
            yield j, st, sl, extra, centre


def step(x, v, integral, ref, origin, params, decay=1.):
    j, st, sl, extra, centre = params
    integral = np.where(ref*integral < 0, integral*decay, integral)
    err = ref-v
    u = .02*err + integral
    integral = np.where(abs(u) > .012, integral*.99, integral+.2/HZ*err)
    torque = np.clip(u, -.012, .012)*1000
    load = extra*np.clip(.5+(origin+x-centre)/.004, 0, 1)
    accel = (torque - np.copysign(sl+load, np.where(v == 0, torque, v)))/(2000*np.pi*j)
    new = v + accel/HZ
    new[(v*new < 0) | ((v == 0) & (abs(torque) <= st+load))] = 0
    x = x + (v+new)/(2*HZ)
    return x, new, integral


def replay(a, params):
    columns = np.atleast_2d(params).T
    ticks = np.rint((a['t'] - a['t'][0])*HZ).astype(int)
    x = np.zeros_like(columns[0], dtype=float)
    v = x.copy()
    integral = x.copy()
    positions, currents = [], []
    for ref, count in zip(a['ref'], np.diff(ticks, append=ticks[-1])):
        positions.append(x.copy())
        currents.append(np.clip(.02*(ref-v) + integral, -.012, .012)/.04)
        for _ in range(count):
            x, v, integral = step(x, v, integral, ref, a['pos'][0], columns)
    return np.array(positions), np.array(currents)


def errors(a, params):
    x, iq = replay(a, params)
    dx = (a['pos']-a['pos'][0])[:, None]
    return np.sqrt(np.mean((360*(x-dx))**2, axis=0)), np.sqrt(np.mean((iq-a['iq_ref'][:,None])**2, axis=0))


def fit(train):
    params = np.array(list(grid()))
    loss, current = errors(train, params)
    groups = []
    for varied in (False, True):
        idx = np.flatnonzero((params[:,3] > 0) == varied)
        ranked = idx[np.argsort(loss[idx], kind='stable')]
        groups.append(np.column_stack([params[ranked],loss[ranked],current[ranked]]))
    ramp = groups[1]
    return [*groups, ramp[ramp[:,1]+ramp[:,3] < 12]]


if __name__ == '__main__':
    trials = inputs()
    for name, group in zip(('constant','ramp','bounded'),fit(trials['Slow'])):
        np.savetxt(name+'.csv',group[:30],delimiter=',',fmt='%.10g',
                   header='J,static_mNm,sliding_mNm,extra_mNm,centre_turn,rmse_deg,rmse_A',comments='')
        print(name,len(group),group[0],sum(group[:,5]<=1.1*group[0,5]))
