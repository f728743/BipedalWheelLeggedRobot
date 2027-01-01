"""Два момента запуска TC1, пассивная проверка CAN и IMU. Без аргумента стенда только файлы."""
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from analyze import FRAME, END, SLOTS, require
from can_events import split, inspect_events, nearest_gap

ORDER = ('near', 'far', 'far', 'near')
OFFSETS = dict(near=98750, far=101250)


def measure(data, phase):
    tl1, events, lost = split(data)
    report = inspect_events(tl1, events, lost)
    rows = list(FRAME.iter_unpack(tl1[:-END.size]))
    require(not lost and len(rows) == SLOTS, 'Нужны все такты и события')
    times = [rx for rx, ident, _, dlc, flags, _ in events
             if not flags and dlc == 8 and ident in (33, 65, 2017)]
    left = [rx for rx, ident, _, dlc, flags, _ in events if not flags and dlc == 8 and ident == 33]
    require(left and rows[0][2]-left[0] == OFFSETS[phase], 'Не подтверждена фаза по ID 1')
    stats = {k: dict(close=0, failed_close=0, other=0, failed_other=0)
             for k in ('planned', 'actual', 'planned_id1')}
    failures = []
    # После последнего снимка нет данных о следующих 100 мкс. Исключаем последний такт.
    for r in rows[:-1]:
        due, start, end = r[2:5]
        failed = not r[73] & 1
        gap = nearest_gap(times, start, end)
        for key, close in [('planned', nearest_gap(times, due, due+1100) <= 100),
                           ('actual', gap <= 100),
                           ('planned_id1', nearest_gap(left, due, due+1100) <= 100)]:
            group = 'close' if close else 'other'
            stats[key][group] += 1
            stats[key]['failed_'+group] += int(failed)
        if failed:
            failures.append(dict(tick=r[1], flags=r[72] & 0x1ff, gap_us=gap, read_us=end-start))
    return dict(phase=phase, pre_roll=sum(t < rows[0][2] for t in times),
                bus_errors=report['bus_errors'], bursts=len(report['long_runs63']),
                invalid_imu=report['invalid_imu'], failures=failures, **stats)


def inspect(folder, phase):
    meta = json.loads((folder/'session.json').read_text())
    require(meta['phase'] == phase and not meta['synthetic'], 'Профиль опыта')
    return measure((folder/'run.bin').read_bytes()+(folder/'events.bin').read_bytes(), phase)


def series(root):
    return [inspect(root/f'{i}-{phase}', phase) for i, phase in enumerate(ORDER, 1)]


def bench():
    import odrive
    from odrive.utils import backup_config
    from compare63 import BOARDS, verify, save, record_tc1
    commit = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=HERE, text=True).strip()
    boards = {s: odrive.find_any(serial_number=s, timeout=5) for s in BOARDS}
    root = HERE/time.strftime('phase-%Y%m%d-%H%M%S')
    root.mkdir()
    original = verify(boards, backup_config, root, 'initial', 100)
    results = []
    for i, phase in enumerate(ORDER, 1):
        folder = root/f'{i}-{phase}'
        record_tc1(folder, 100, phase=phase, commit=commit)
        verify(boards, backup_config, root, f'after{i}', 100, original)
        result = inspect(folder, phase)
        results.append(result)
        print(phase, result['planned'], 'ID 1', result['planned_id1'], flush=True)
    save(root/'summary.json', results)
    print('Проверены настройки и состояния обеих Mini после всех четырёх записей', flush=True)


if __name__ == '__main__' and len(sys.argv) == 2:
    if sys.argv[1] == '--attended-phase':
        bench()
    else:
        print(json.dumps(series(Path(sys.argv[1])), indent=2))
