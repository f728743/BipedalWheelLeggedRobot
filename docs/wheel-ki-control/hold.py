"""Одна стендовая проверка без смещения цели. Включает силовой выход."""
import datetime
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
SERIAL = "385935803235"


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def sample(b):
    a = b.axis0
    c = a.controller
    return dict(state=a.current_state, errors=[a.error, a.encoder.error, a.motor.error, c.error],
                pos=a.encoder.pos_estimate, goal=c.input_pos, vel=a.encoder.vel_estimate,
                iq=a.motor.current_control.Iq_measured, ref=a.motor.current_control.Iq_setpoint,
                integral=c.vel_integrator_torque, vbus=b.vbus_voltage,
                input_vel=c.input_vel, input_torque=c.input_torque, ki=c.config.vel_integrator_gain)


def check(r, state):
    require(r['state'] == state and not any(r['errors']), 'state/errors')
    require(r['input_vel'] == r['input_torque'] == 0 and 23 < r['vbus'] < 25.3, 'inputs/bus')
    require(abs(r['vel']) < .8 and abs(r['iq']) < .6 and abs(r['ref']) < .55, 'speed/current')


def hold(b, log):
    a = b.axis0
    c = a.controller
    saved = []

    def temporary(obj, key, value):
        require(a.current_state == 1, 'not idle')
        saved.append((obj, key, getattr(obj, key)))
        setattr(obj, key, value)
        require(math.isclose(getattr(obj, key), value, rel_tol=1e-5), key)

    rest = [log('idle') for _ in range(30)]
    base = rest[-1]['pos']
    for r in rest:
        check(r, 1)
        require(abs(r['pos']-base) < .001 and abs(r['vel']) < .6, 'idle drift')
    try:
        temporary(a.motor.config, 'current_lim', .6)
        temporary(a.motor.config, 'torque_lim', .012)
        temporary(c.config, 'vel_limit', .8)
        require(math.isclose(c.config.vel_integrator_gain, .20, abs_tol=1e-7), 'Ki')
        c.vel_integrator_torque = 0.
        c.input_pos = base
        temporary(a.config, 'watchdog_timeout', .2)
        a.watchdog_feed()
        temporary(a.config, 'enable_watchdog', True)
        r = log('ready')
        check(r, 1)
        require(r['integral'] == 0 and abs(r['ki']-.20) < 1e-7 and abs(r['goal']-base) < 1e-6
                and abs(r['pos']-base) < .0005, 'initial conditions')
        require(a.encoder.is_ready and a.motor.is_calibrated and c.config.control_mode == 3
                and c.config.input_mode == 1 and c.config.enable_overspeed_error
                and c.config.enable_vel_limit and a.current_state == 1, 'guards')
        a.watchdog_feed()
        start = prev = time.monotonic()
        a.requested_state = 8
        time.sleep(.018)
        goal = None
        while True:
            r = log('hold')
            now = time.monotonic()
            check(r, 8)
            if goal is None:
                goal = r['goal']
            require(r['goal'] == goal and abs(goal-base) < .0005, 'goal')
            require(abs(r['ki']-.20) < 1e-7 and abs(r['integral']) < .012, 'integral')
            require(abs(r['pos']-base) < .003 and abs(r['pos']-goal) < .003, 'travel')
            require(now-prev < .065, 'poll delay')
            if now-start >= 5:
                break
            prev = now
            a.watchdog_feed()
            time.sleep(.005)
    finally:
        a.requested_state = 1
        time.sleep(.035)
        last = log('stop')
        require(last['state'] == 1, 'IDLE not confirmed')
        for obj, key, value in reversed(saved):
            require(a.current_state == 1, 'unexpected restart')
            setattr(obj, key, value)
        check(last, 1)


def main():
    import odrive
    from odrive.utils import backup_config
    ref = json.loads((ROOT.parent/'wheel-restart/First.json').read_text())['config']
    b = odrive.find_any(serial_number=SERIAL, timeout=5)
    require(b.serial_number == int(SERIAL, 16) and b.axis0.config.can_node_id == 1, 'board')
    a = b.axis0
    with (ROOT/'Run.jsonl').open('x', buffering=1) as f:
        start = time.monotonic()

        def log(phase):
            r = dict(phase=phase, t=time.monotonic()-start, **sample(b))
            print(json.dumps(r), file=f)
            if phase not in ('idle','hold'):
                print(r, flush=True)
            return r

        print(json.dumps(dict(date=datetime.datetime.now().astimezone().isoformat(),
                              serial=SERIAL, axis=0)), file=f)
        first = log('initial')
        cfg = backup_config(b)
        with (ROOT/'Before.json').open('x') as out:
            json.dump(cfg, out, sort_keys=True, indent=2)
        require(cfg == ref and len(cfg) == 307, 'config changed')
        check(first, 1)
        require(a.motor.config.direction == 1 and a.encoder.config.cpr == 16384
                and a.encoder.is_ready and a.motor.is_calibrated, 'axis')
        for n in range(5, 0, -1):
            print(n, flush=True)
            time.sleep(1)
        require(backup_config(b) == cfg, 'configuration')
        check(log('before_idle'), 1)
        time.sleep(.4)
        try:
            hold(b, log)
        finally:
            last = log('final')
            same = backup_config(b) == cfg
            print(json.dumps(dict(config_matches=same)), file=f)
            print('config matches', same)
            require(same, 'restore')
            check(last, 1)


if __name__ == '__main__':
    if sys.argv[1:] != ['--one-hold-ki-control']:
        raise SystemExit('Запуск только с явным выбором стендовой пробы')
    main()
