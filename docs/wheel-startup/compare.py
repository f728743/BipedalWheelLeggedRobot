"""Сравнение первого непрерывного участка удержания с контрольной пробой из IDLE."""
import json
from pathlib import Path
import sys
from statistics import mean

ROOT = Path(__file__).resolve().parent


def segment(rows):
    states = []
    hold = []
    for r in rows:
        if 'state' not in r:
            continue
        if not states or states[-1] != r['state']:
            states.append(r['state'])
        if any(r['errors']):
            raise ValueError(f"Ошибка оси в записи: {r}")
        if r['state'] == 8:
            if 'pos' in r:
                hold.append(r)
        elif hold:
            break
    return states, hold


def metrics(rows):
    if not rows:
        raise ValueError('Нет данных удержания')
    if len({r['goal'] for r in rows}) != 1:
        raise ValueError('Цель менялась')
    pos = [r['pos'] for r in rows]
    return dict(n=len(rows), seconds=rows[-1]['t']-rows[0]['t'],
                span_deg=(max(pos)-min(pos))*360,
                initial_error_deg=(pos[0]-rows[0]['goal'])*360,
                max_error_deg=max(abs(x-rows[0]['goal']) for x in pos)*360,
                peak_iq=max(abs(r['iq']) for r in rows),
                mean_iq=mean(r['iq'] for r in rows),
                integral_min=min(r['integral'] for r in rows),
                integral_max=max(r['integral'] for r in rows))


def main(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    states, h = segment(rows)
    transition = any(a == 7 and b == 8 for a, b in zip(states, states[1:]))
    print('Состояния', states, 'переход 7 → 8 записан:', transition)
    print('Всё удержание', metrics(h))
    control = ROOT.parent/'wheel-ki-control/Run.jsonl'
    ref = [r for r in map(json.loads, control.read_text().splitlines()) if r.get('phase') == 'hold']
    duration = min(r[-1]['t']-r[0]['t'] for r in (ref, h))
    for label, series in [('USB', h), ('Из IDLE', ref)]:
        print(label, metrics([r for r in series if r['t']-series[0]['t'] <= duration]))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
