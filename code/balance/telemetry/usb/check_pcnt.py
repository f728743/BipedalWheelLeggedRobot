"""Повторная проверка записей TP1 без оборудования. Считываем только файлы."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from pcnt_control import ESP, payload
from analyze import analyze, distribution, END, FRAME, SLOTS, require
from pulses import MODES, PULSE, inspect, unpack


def check(folder, mode):
    def load(name):
        return json.loads((folder/name).read_text())

    meta = load('session.json')
    require(meta['serial'] == ESP and meta['profile'] == 'TP1' and meta['twai'] == mode
            and not meta['mini_power'] and not meta['synthetic'] and not meta['motion_enabled']
            and meta['period_us'] == 5000 and meta['i2c_hz'] == 400000 and meta['pcnt_gpio'] == 4,
            'Условия контроля')
    data = payload(folder)
    repeat = load('repeat.json')
    require(repeat['equal'] and hashlib.sha256(data).hexdigest() == repeat['sha256']
            and repeat['blocks'] == (len(data)+4095)//4096, 'Повтор D')
    tl1, events, pcnt, _ = inspect(data, mode)
    report = analyze(tl1)
    require(events == load('events.json') and pcnt == load('pulses.json')
            and dict(report, events_dropped=events['dropped']) == load('report.json'), 'Расхождение отчётов')
    require(not report['synthetic'] and report['saved'] == SLOTS and not report['inputs_ok']
            and not report['late'] and not events['total'], 'Неполный контроль или трафик CAN')
    rows = list(FRAME.iter_unpack(tl1[:-END.size]))
    samples = list(PULSE.iter_unpack(unpack(data, mode)[1]))
    counts = [v for p in samples for v in p[3:6]]
    excluded = [dict(tick=r[1], before_us=p[0]-r[2], end_us=p[2]-r[2])
                for p, r in zip(samples, rows) if p[0]-r[2] > 50 or p[2]-r[2] > 2050]
    require(len(excluded) == pcnt['fixed']['excluded'] and not pcnt['missing_samples'],
            'Проверить показания PCNT')
    return dict(excluded_fixed=excluded, commit=meta['commit'], saved=report['saved'], invalid_imu=pcnt['invalid_imu'],
                raw_pcnt_range=[min(counts), max(counts)], pcnt_samples=len(counts),
                dt_us=report['timing']['dt_us'], read_us=report['timing']['read_us'],
                tl1_peak_us=report['peak_us'], window_end_us=pcnt['window_end_us'],
                before_us=distribution([p[0]-r[2] for p, r in zip(samples, rows)]),
                mean_y_g=sum(r[67] for r in rows[:400])/(400*8192),
                bursts=dict(Counter(r[72] >> 13 for r in rows)),
                faults=report['faults'], first_tick=next(r[1] for r in rows if r[-3]),
                zero_faults=[r[1] for r in rows if r[-3] & 2])


if __name__ == '__main__':
    root = Path(sys.argv[1])
    results = {mode: check(root/mode, mode) for mode in MODES}
    require(len({item['commit'] for item in results.values()}) == 1, 'Разные версии')
    print(json.dumps(results, indent=2))
