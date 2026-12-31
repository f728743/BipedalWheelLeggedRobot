"""Жёсткая нога. Плоскость XY файла STEP, комплексные координаты в мм."""
import cmath
import csv
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

OUT = Path(__file__).resolve().parent/'knee75'
PACKS = {'Tattu': 220., 'Molicel': 865.}
D = 54 + 54j
R_MM = 98.665


def pose(knee=75.):
    # В системе AB луч BC направлен под углом колена, BW противоположен BC.
    e = cmath.rect(1., math.radians(knee))
    c = 165 + 38*e
    alpha = math.acos((abs(c)**2 + abs(D)**2 - 165**2)/(2*abs(D)*abs(c)))
    rot = cmath.rect(1., cmath.phase(D)-alpha-cmath.phase(c))
    return 165*rot, c*rot, (165-165.45*e)*rot


def category(part):
    if part == 'Battary':
        return 'pack'
    if part == 'MotorWGG6013-9':
        return 'hip'
    if part in ('MotorWGG6010-8', 'Wheel', 'Tire'):
        return 'axle'
    if part.startswith('Bearing') and part != 'BearingSpacer':
        return 'bearing'
    if part.endswith('Shaft') or part.startswith('PCBStandoff'):
        return 'metal'
    if part in ('Odrive36', 'Encoder', 'DC-DCStepDown', 'IMU', 'CAN', 'ESP32S3', 'ESP32S3BreakoutBoard'):
        return 'board'
    return 'plastic'


@lru_cache(None)
def geometry(knee):
    with (OUT/'step.csv').open() as f:
        rows = [(p, complex(float(x), float(y)), float(z), float(v), float(i))
                for p,x,y,z,v,i in list(csv.reader(f))[1:]]
    origin, = {xy for p,xy,*_ in rows if p == 'MotorWGG6013-9'}
    assert len(rows) == 98
    b, c, w = pose(knee)
    old = {}
    for side in (False, True):
        # Середина колеи STEP при Z = 1348,34 мм.
        def point(name):
            pos, = [xy-origin for p,xy,z,*_ in rows if p == name and (z > 1348.34) == side]
            return pos
        bo, co = point('KneeLowerShaft'), point('KneeUpperShaft')
        assert abs(bo-(co-bo)*165.45/38-point('Tire')) < .01
        old[side] = bo, co

    result = []
    for p,xy,z,vol,r2 in rows:
        pos = xy-origin
        bo, co = old[z > 1348.34]
        if p in ('Thigh', 'ThighInner'):
            pos *= b/bo
        elif p == 'ThighUpperLink':
            pos = D + (pos-D)*(c-D)/(co-D)
        elif (p in ('LowerLeg', 'MotorCap', 'MotorWGG6010-8', 'Wheel', 'Tire')
              or p.startswith('Knee') or (p.startswith('Bearing') and abs(pos-bo) < 40)):
            pos = b + (pos-bo)*(c-b)/(co-bo)
        if p in ('Tire', 'MotorWGG6010-8'):
            assert abs(pos-w) < .01
        result.append((category(p), pos-w, vol, r2))
    return result


@dataclass(frozen=True)
class Body:
    total: float       # кг, с колёсами
    x: float           # м, ЦМ наклоняемой части относительно W
    z: float
    inertia: float     # кг·м² вокруг собственного ЦМ

    @property
    def h(self):
        return math.hypot(self.x, self.z)

    @property
    def pitch(self):
        return -math.degrees(math.atan2(self.x, self.z))


@lru_cache(None)
def body(pack, lock_g=10., shift_mm=0., knee=75., leg_factor=1.):
    rows = geometry(knee)
    # Относительные веса по объёму. Остаток включает проводку и крепёж.
    density = dict(metal=7.8, bearing=5., board=2., plastic=.8)
    b, _, w = pose(knee)
    weights = [(p, v*density[g]*(leg_factor if p.imag < -w.imag else 1.), r2)
               for g,p,v,r2 in rows if g in density]
    norm = (3647-900-2*319)/sum(m for _,m,_ in weights)
    parts = [(p, norm*m, r2) for p,m,r2 in weights]
    for group, mass, shift in [('hip', 638., 0.), ('pack', PACKS[pack], shift_mm)]:
        volume = sum(v for g,_,v,_ in rows if g == group)
        parts.extend((p+shift, mass*v/volume, r2) for g,p,v,r2 in rows if g == group)
    parts.append((b-w, 2*lock_g, 0.))
    m = sum(m for _,m,_ in parts)
    center = sum(p*m for p,m,_ in parts)/m
    inertia = sum(m*(r2+abs(p-center)**2) for p,m,r2 in parts)
    total = (3647+2*lock_g+PACKS[pack])/1000
    assert abs(m/1000+.9-total) < 1e-10
    return Body(total, center.real/1000, center.imag/1000, inertia*1e-9)
