"""Offline screening of motion immediately before release. Seconds and mm."""
import csv
from math import tau
from pathlib import Path

MM_PER_TURN = tau * 98.665 / 8


def interpolate(points, t):
    for (a, x), (b, y) in zip(points, points[1:]):
        if a <= t <= b:
            if b - a > .025:
                raise ValueError('gap exceeds 25 ms')
            return x + (y-x)*(t-a)/(b-a)
    raise ValueError('outside recording')


def motion(points, end, noise):
    """Three adjacent 40 ms windows must all exceed noise in the same direction."""
    if any(b-a <= 0 or b-a > .025 for (a,_),(b,_) in zip(points,points[1:])
           if b > end-.12 and a < end):
        raise ValueError('invalid sampling interval')
    p = [interpolate(points, end - i*.04) for i in (3, 2, 1, 0)]
    steps = [b-a for a,b in zip(p,p[1:])]
    same = min(steps) > noise or max(steps) < -noise
    steady = same and max(map(abs,steps)) <= 2*min(map(abs,steps))
    return steps, steady


if __name__ == '__main__':
    docs = Path(__file__).resolve().parents[2]/'docs'
    for name in ['wheel-one/One','wheel-slow/Slow','wheel-vt/VT-velocity']:
        path = docs/(name+'.csv')
        if not path.exists():
            print('Missing local log', path)
            continue
        with path.open() as f:
            rows = list(csv.DictReader(f))
        def phase(names):
            return [(float(r['t']),float(r['pos'])*MM_PER_TURN) for r in rows if r['phase'] in names]
        base = phase(['zero'])
        move = phase(['pulse','forward'])
        noise = max(y for _,y in base)-min(y for _,y in base)
        results = [(t,*motion(move,t,noise)) for t,_ in move if t-move[0][0] >= .12]
        print(name,'noise',round(noise,4),'last',results[-1], 'steady ends',[round(t,4) for t,_,steady in results if steady])
