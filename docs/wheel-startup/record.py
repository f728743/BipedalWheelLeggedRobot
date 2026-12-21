"""Пассивная запись с момента обнаружения USB. Питанием не управляет."""
import argparse
import datetime
import json
from pathlib import Path
import time

SERIAL = '385935803235'


def capture(b, write, clock=time.monotonic, sleep=time.sleep):
    if b.serial_number != int(SERIAL, 16) or b.axis0.config.can_node_id != 1:
        raise ValueError('Не совпадает серийный номер или CAN ID')
    a = b.axis0
    c = a.controller
    start = clock()
    previous = None
    hold_start = None
    while clock()-start < 30:
        t = clock()-start
        state = a.current_state
        errors = [a.error, a.motor.error, a.encoder.error, c.error]
        if state != previous or any(errors):
            write(dict(event='state', t=t, state=state, errors=errors))
            previous = state
        if any(errors):
            return 'errors'
        if state != 8:
            hold_start = None
        elif hold_start is None:
            hold_start = t
        write(dict(t=t, state=state, errors=errors, pos=a.encoder.pos_estimate,
                   goal=c.input_pos, vel=a.encoder.vel_estimate, integral=c.vel_integrator_torque,
                   iq=a.motor.current_control.Iq_measured, ref=a.motor.current_control.Iq_setpoint,
                   vbus=b.vbus_voltage, ki=c.config.vel_integrator_gain, mode=c.config.control_mode,
                   input_vel=c.input_vel, input_torque=c.input_torque, end=clock()-start))
        if hold_start is not None and t-hold_start >= 10:
            return 'hold'
        sleep(.005)
    return 'timeout'


def main():
    import odrive
    parser = argparse.ArgumentParser()
    parser.add_argument('--wait', type=int, default=5)
    wait = parser.parse_args().wait
    print('Ожидание USB', SERIAL, flush=True)
    b = odrive.find_any(serial_number=SERIAL, timeout=wait)
    now = datetime.datetime.now().astimezone()
    path = Path(__file__).with_name(now.strftime('USB-%Y%m%d-%H%M%S.jsonl'))
    with path.open('x', buffering=1) as f:
        def write(row):
            print(json.dumps(row), file=f)
            if 'event' in row:
                print(row, flush=True)
        write(dict(event='begin', date=now.isoformat(), serial=SERIAL, axis=0))
        result = capture(b, write)
        write(dict(event='end', result=result))


if __name__ == '__main__':
    main()
