"""Повторная сверка четырёх записей TC1 и состояний двух плат без USB."""
import json
from pathlib import Path
import sys
from statistics import mean

from compare63 import BOARDS, RIGHT, KEY, check_config, require, inspect_log, groups
from can_events import split, inspect_events, nearest_gap
from analyze import FRAME, END


def load(path):
    return json.loads(path.read_text())


def verify_trial(root):
    require(load(root/'complete.json') == dict(verified=True, right_axis1_ms=[100, 0, 0, 100]),
            'Нет подтверждения возврата параметров')
    for s, (node, _) in BOARDS.items():
        initial = load(root/f'backup-{node}.json')
        check_config(initial, node)
        require(initial[KEY] == 100, 'Начальное значение ID 63')
        for phase in ('initial', 'before', 'muted', 'middle', 'end', 'restored', 'final'):
            state = load(root/f'{phase}-{node}.json')
            period = 0 if s == RIGHT and phase in ('muted', 'middle', 'end') else 100
            require(state['serial'] == s and len(state['axes']) == 2, 'Плата')
            for axis, ident, ms in zip(state['axes'], (node, 63), (100, period)):
                require(axis == dict(node=ident, state=1, errors=[0]*4, period=ms), phase)
    result = {}
    for trial, period in [('both', 100), ('single', 0), ('single-repeat', 0), ('both-again', 100)]:
        p = root/trial
        meta = load(p/'session.json')
        require(meta['right_axis1_ms'] == period and meta['profile'] == 'TC1'
                and not meta['synthetic'] and not meta['motion_enabled'], 'Условия опыта')
        tl1 = (p/'run.bin').read_bytes()
        data = tl1+(p/'events.bin').read_bytes()
        _, received, lost = split(data)
        events = inspect_events(tl1, received, lost)
        times = [t for t, ident, _, size, flags, _ in received
                 if ident in (33, 65, 2017) and size == 8 and not flags]
        wheels = inspect_log(tl1)
        nearby = groups(data)
        for key, info in [('events', events), ('wheels', wheels), ('groups', nearby)]:
            require(json.loads(json.dumps(info)) == load(p/f'{key}.json'), key)
        require(wheels['saved'] == 6400 and not wheels['synthetic'] and not events['dropped'],
                'Полнота записи')
        for hb in wheels['nodes'].values():
            require(hb['received'] >= 319 and hb['states'] == {1: hb['received']}
                    and hb['errors'] == {'0x0': hb['received']}, 'Проверить рабочую ось')
        rows = list(FRAME.iter_unpack(tl1[:-END.size]))
        gaps = [nearest_gap(times, r[3], r[4]) for r in rows]
        result[trial] = dict(right_axis1_ms=period,
            windows_within_100us=sum(g <= 100 for g in gaps),
            invalid_rx_gap_us=[g for g, r in zip(gaps, rows) if not r[73] & 1],
            mean_y_g=round(mean(r[67] for r in rows[:400])/8192, 4),
            hb1=wheels['nodes'][1]['received'], hb2=wheels['nodes'][2]['received'],
            hb63=events['hb63'], rx_total=events['total'], max_run63=max(events['runs63'], default=0),
            wheel_rx_gap_us=wheels['wheel_rx_gap_us']['median'],
            runs_over_two=sum(n for length,n in events['runs63'].items() if length>2),
            bus_errors=events['bus_errors'], invalid_imu=events['invalid_imu'],
            invalid_rx_overlap=nearby['invalid_overlap'], peak_us=wheels['peak_us'])
    return result


if __name__ == '__main__':
    print(json.dumps(verify_trial(Path(sys.argv[1])), indent=2))
