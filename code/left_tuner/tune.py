import time
S = ['385935803235', '346437783235']

def check(b, n):
    if b.serial_number != int(S[n - 1], 16):
        raise ValueError('serial')
    a = b.axis0
    c = a.controller
    info = (a.config.can_node_id, b.axis1.config.can_node_id, c.config.control_mode, c.config.input_mode, a.motor.config.direction, a.encoder.config.cpr, c.input_vel, c.input_torque, a.encoder.is_ready, a.motor.is_calibrated, c.config.circular_setpoints, a.motor.config.current_lim)
    print(n, info, flush=True)
    if info != (n, 63, 3, 1, 1 if n == 1 else -1, 16384, 0, 0, True, True, False, 15):
        raise ValueError('config')

def read(b):
    a = b.axis0
    c = a.controller
    return [c.input_pos, a.encoder.pos_estimate, a.motor.current_control.Iq_measured, a.encoder.vel_estimate, b.vbus_voltage, a.current_state, a.error, a.encoder.error, a.motor.error, c.error]
import csv, time, math, sys

def profile():
    for (phase, count) in [('before', 24), ('out', 48), ('hold', 48), ('back', 48), ('after', 72)]:
        for i in range(1, count + 1):
            x = 0.003 * (1 - math.cos(math.pi * i / count))
            yield (phase, {'out': x, 'hold': 0.006, 'back': 0.006 - x}.get(phase, 0.0))
import json
from pathlib import Path

def run(b, w, values, base, *, ki=0.2, kp=30):
    if (ki,kp) not in ((.2,30),(.18,30),(.16,30),(.22,30),(.2,28),(.2,32)):
        raise ValueError("outside test grid")
    if (ki,kp) != (.2,30) and values != [.04]:
        raise ValueError("fixed velocity gain required")
    check(b, 1)
    c = b.axis0.controller
    cfg = c.config
    orig = cfg.vel_gain
    old_i, old_p = cfg.vel_integrator_gain, cfg.pos_gain
    if not (abs(orig - 0.02) < 1e-07 and abs(cfg.vel_integrator_gain - 0.2) < 1e-06 and (cfg.pos_gain == 30) and (abs(c.input_pos - base) < 1e-05)):
        raise ValueError('baseline')
    start = time.monotonic()
    last = base

    def sample(phase):
        t = time.monotonic()
        r = read(b)
        (u, p, iq, v, V) = r[:5]
        z = c.vel_integrator_torque
        w.writerow([trial, k, phase, time.monotonic() - start, *r, z])
        if r[5:] != [8, 0, 0, 0, 0] or not (math.isfinite(z) and abs(u - last) < 0.0001 and (abs(p - u) < 0.008) and (abs(p - base) < 0.014) and (abs(iq) < 1) and (abs(v) < 1) and (23 < V < 25.3) and (phase not in ('init', 'before') or abs(p - base) < 0.001) and (time.monotonic() - t < 0.15)):
            raise RuntimeError(phase, r)
        return p - u
    for (trial, k) in enumerate(values, 1):
        print(trial, k, flush=True)
        check(b, 1)
        for _ in range(15):
            sample('init')
            time.sleep(0.017)
        try:
            if k not in GRID:
                raise ValueError('gain outside grid')
            if k != 0.02:
                cfg.vel_gain = k
            if abs(cfg.vel_gain - k) > 1e-07:
                raise ValueError('gain')
            if ki != .2:
                cfg.vel_integrator_gain = ki
            if kp != 30:
                cfg.pos_gain = kp
            if abs(cfg.vel_integrator_gain - ki) > 1e-6 or cfg.pos_gain != kp:
                raise RuntimeError("gain readback")
            errors = []
            for (phase, delta) in profile():
                if phase in ('out', 'back'):
                    last = base + delta
                    c.input_pos = last
                time.sleep(0.017)
                errors.append(sample(phase))
            print('settled in final 20 samples', max(map(abs, errors[-20:])) <= 0.001)
            for i in range(160):
                time.sleep(0.017)
                errors.append(sample('observe'))
            if max(map(abs, errors[-30:])) > 0.001:
                raise RuntimeError('not settled at end of observation')
            print('peak', 360 * max(map(abs, errors)), flush=True)
        finally:
            try:
                if ki != .2:
                    cfg.vel_integrator_gain = old_i
                if kp != 30:
                    cfg.pos_gain = old_p
            finally:
                if k != 0.02:
                    cfg.vel_gain = orig
            if cfg.vel_integrator_gain != old_i or cfg.pos_gain != old_p:
                raise RuntimeError("restore I/P")
            print('readback', cfg.vel_gain, flush=True)
            if cfg.vel_gain != orig:
                raise RuntimeError('restore')
        for _ in range(30):
            sample('restored')
            time.sleep(0.017)
import argparse
from statistics import median
from collections import defaultdict
ROOT = Path(__file__).resolve().parent
GRID = (0.02, 0.022, 0.025, 0.03, 0.035, 0.038, 0.04)
HEADER = 'trial,gain,phase,t,target,pos,iq,vel,vbus,state,axis_error,encoder_error,motor_error,controller_error,integrator'.split(',')

def score(path):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    expected = [('init', 0)] * 15 + list(profile()) + [('observe', 0)] * 160 + [('restored', 0)] * 30
    if len(rows) != len(expected):
        raise ValueError(f'Неполный прогон {path}')
    base = float(rows[0]['target'])
    gain = float(rows[0]['gain'])
    prev = -1
    motion = []
    peaks = []
    tail = []
    currents = []
    for (r, (phase, offset)) in zip(rows, expected):
        if r['phase'] != phase or gain not in GRID or float(r['gain']) != gain:
            raise ValueError(path)
        (t, u, p, iq, v, V, state, *faults) = map(float, [r[k] for k in HEADER[3:-1]])
        if not (prev < t and state == 8 and (not any(faults)) and (abs(iq) < 1) and (abs(v) < 1) and (23 < V < 25.3) and (abs(u - base - offset) < 0.0001) and (abs(p - u) < 0.008) and (abs(p - base) < 0.014)):
            raise ValueError(f'Неверные данные или нарушение порога {path} {t}')
        prev = t
        e = abs(p - u) * 360
        if phase in ('init', 'restored'):
            continue
        peaks.append(e)
        currents.append(abs(iq))
        if phase in ('out', 'back'):
            motion.append(e)
        if phase == 'after':
            tail.append(e)
        if phase == 'observe' and e > 0.36:
            late = True
        if phase == 'before':
            late = False
    if max(peaks[-30:]) > 0.36:
        raise ValueError('Не установилось положение')
    return (gain, (max(tail[-20:]) <= 0.36 and (not late), math.sqrt(sum((x * x for x in motion)) / len(motion)), max(peaks), max(currents)))

def rank(data):

    def key(k):
        a = data[k]
        return (-sum((x[0] for x in a)) / len(a), median((x[1] for x in a)), max((x[2] for x in a)), max((x[3] for x in a)))
    return sorted(data, key=key)

def report(data):
    print('vel_gain  зачёт  RMS°  пик°  |Iq| A')
    for k in rank(data):
        a = data[k]
        n = sum((x[0] for x in a))
        print(f'{k:.3f}     {n}/{len(a)}   {median((x[1] for x in a)):.3f} {max((x[2] for x in a)):.3f} {max((x[3] for x in a)):.3f}')
    ok = [k for k in rank(data) if len(data[k]) >= 3 and all((x[0] for x in data[k]))]
    print('Подтверждено:', ok or 'нет')

def search(trial):
    data = defaultdict(list)
    for k in GRID:
        data[k].append(trial(k))
    for k in rank(data)[:2]:
        for _ in range(2):
            data[k].append(trial(k))
    return data

def live():
    import odrive
    from odrive.utils import backup_config
    b = odrive.find_any(serial_number=S[0], timeout=4)
    check(b, 1)
    ref = json.loads((ROOT / 'reference.json').read_text())
    dest = ROOT / time.strftime('run-%Y%m%d-%H%M%S')
    dest.mkdir()

    def verify():
        if backup_config(b) != ref:
            raise ValueError('Конфигурация отличается от эталона')
    verify()
    (dest / 'before.json').write_text(json.dumps(backup_config(b), indent=2))
    base = b.axis0.controller.input_pos

    def trial(k):
        verify()
        path = dest / f'Gain-{k:.3f}-{time.time_ns()}.csv'
        with path.open('x', buffering=1) as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            run(b, w, [k], base)
        verify()
        return score(path)[1]
    return search(trial)
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live-left', action='store_true')
    parser.add_argument('--logs', type=Path, default=ROOT / 'logs')
    args = parser.parse_args()
    if args.live_left:
        if input('Снято колесо, свободен вал, стенд закреплен, питание можно отключить. Введите LEFT-1 для 11 движений: ') != 'LEFT-1':
            sys.exit(1)
        data = live()
    else:
        data = defaultdict(list)
        for path in sorted(args.logs.glob('Gain-*.csv')):
            (k, result) = score(path)
            data[k].append(result)
        if not data:
            sys.exit('Нет данных')
    report(data)
