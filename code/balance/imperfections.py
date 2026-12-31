"""Проверка чувствительности LQR. Все моменты приведены к выходу одного колеса."""
import csv
import math
from dataclasses import dataclass, replace, astuple
from balance import model, gain, step, run, mj, np, plt, DT, R


@dataclass(frozen=True)
class Case:
    dead: float = 0
    gap_deg: float = 0
    ripple: float = 0
    delay_ms: int = 0
    jitter_ms: int = 0
    imu_deg: float = 0
    takeup_dps: float = 25
    hz: float = 10


def simulate(m, k, case, seed, cap=.096, mode="subtract", angle=3, force=0, ticks=0, outage=0,
             controller=None, *, observe=None, release_dead=None, ramp_ticks=0, second=None, radius=R):
    d = mj.MjData(m)
    encoder_scale = R/radius  # Энкодер измеряет вращение, контроллер использует номинальный радиус.
    d.qpos[1] = math.radians(angle)
    x, p, v, w = 0., d.qpos[1], 0., 0.
    noise, timing, phase = np.random.SeedSequence(seed).spawn(3)
    errors = np.random.default_rng(noise).normal(size=(6000,2))*math.radians(case.imu_deg)
    j = case.jitter_ms//5
    arrivals = np.arange(6000)+case.delay_ms//5+np.random.default_rng(timing).integers(-j,j+1,6000)
    assert case.delay_ms >= case.jitter_ms
    phi = np.random.default_rng(phase).uniform(0,2*math.pi)
    pending = {}
    receive = getattr(controller, "receive", None)
    last, held, gap = -1, 0., 0.
    tr = []
    for n, (ep,ew) in enumerate(errors):
        cmd = -(k[0]*x + k[1]*(p+ep) + k[2]*v + k[3]*(w+5*ew))
        if controller is not None:
            cmd = controller(x*encoder_scale, p+ep, v*encoder_scale, w+5*ew, cap)
        pending[arrivals[n]] = (n, max(-cap,min(cap,cmd)))
        fresh = False
        if n in pending:
            seq, val = pending.pop(n)
            if seq > last and not (200 <= n < 200+outage):
                last, held = seq, val
                fresh = True
        applied = receive(n,fresh,held,p+ep,w+5*ew,cap) if receive else held
        dead = case.dead if release_dead is None or n < 200+ticks else release_dead
        u = math.copysign(max(0.,abs(applied)-dead),applied)
        if mode == "limit":
            u = max(-cap+dead,min(cap-dead,applied))
        elif mode == "rescale":
            u *= cap/(cap-dead)
        if u:
            u += case.ripple*math.sin(2*math.pi*case.hz*n*DT+phi)
        u = max(-cap,min(cap,u))
        # Доля такта, оставшаяся после выбора зазора при заданной скорости.
        if u and case.gap_deg:
            target = math.copysign(case.gap_deg/2,u)
            travel = case.takeup_dps*DT
            delta = target-gap
            gap += max(-travel,min(travel,delta))
            u *= max(0.,1-abs(delta)/travel)
        if force and n == 200:
            # Горизонтальная сила в центре масс корпуса в мировой системе.
            d.xfrc_applied[2,0] = force
        if force and 200+ticks <= n <= 200+ticks+ramp_ticks:
            i = n-200-ticks
            # Средняя сила за шаг при линейном снятии нагрузки.
            d.xfrc_applied[2,0] = force*(1-(i+.5)/ramp_ticks) if i < ramp_ticks else 0.
        if second is not None:
            start, duration, level = second
            if n == start:
                d.xfrc_applied[2,0] = level
            elif n == start+duration:
                d.xfrc_applied[2,0] = 0.
        if observe is not None:
            observe(n, x, p, v, w, cmd, applied, u)
        x,p,v,w = step(m,d,u,radius=radius)
        tr.append(((n+1)*DT,x,math.degrees(p),v,u,int(abs(u)>=cap)))
        if abs(tr[-1][2]) >= 30:
            break
    return np.array(tr)


def metrics(tr, start=600):
    tail = abs(tr[start-1:])
    peaks = tail[:,[2,1,3]].max(axis=0) if len(tail) else [np.nan]*3
    reason = 'cutoff' if abs(tr[-1,2])>=30 else '+'.join(
        name for name,z,lim in zip(['tilt','position','speed'],peaks,[1,.1,.05]) if z>lim)
    return [reason or 'pass', tr[-1,0], *peaks, tr[:,5].mean()]


mix = Case(.01,.25,.01,10,5,.1)
cases = {'ideal':Case(), 'mix':mix}
for field in ('dead','gap_deg','ripple','delay_ms','imu_deg'):
    cases[field] = Case(**{field:getattr(mix,field)})
    changes = {field:0}
    if field=='delay_ms':
        changes['jitter_ms']=0
    cases['without_'+field] = replace(mix,**changes)
cases['timing'] = Case(delay_ms=10,jitter_ms=5)
cases['fixed'] = replace(mix,jitter_ms=0)
for speed in (10,50,100):
    cases[f'mix_{speed}'] = replace(mix,takeup_dps=speed)
for field,values in dict(dead=[.02,.04,.06],gap_deg=[.125,.5],ripple=[.02,.04],
                         delay_ms=[20,25,30,35],imu_deg=[.25,.5,1]).items():
    for value in values:
        cases[f'{field}_{value}'] = Case(**{field:value})
for hz in (2,5,20):
    cases[f'ripple_{hz}Hz'] = Case(ripple=.01,hz=hz)


if __name__ == '__main__':
    with open('sensitivity.csv','w',newline='') as file:
        out = csv.writer(file,lineterminator='\n')
        out.writerow(['pack','case','seed',*Case.__annotations__,'result','end_s',
                      'tail_deg','tail_m','tail_mps','sat_fraction'])
        for pack,mass in [('Tattu',3.867),('Molicel',4.512)]:
            m = model(mass,.18)
            k = gain(m)
            for name,c in cases.items():
                scores = []
                for seed in range(30 if name.startswith(("mix","without_","fixed")) else 3):
                    tr = simulate(m,k,c,seed)
                    if name in ('ideal','delay_ms'):
                        np.testing.assert_allclose(tr,run(m,k,3,.096,c.delay_ms,0,30)[1])
                    row = metrics(tr)
                    scores.append(row[0])
                    out.writerow([pack,name,seed,*astuple(c),*row])
                if name in list(cases)[:17] or scores.count('pass')<3:
                    print(pack,name,*scores,flush=True)
