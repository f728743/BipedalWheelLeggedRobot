"""Только опрос удержания левого колеса. Вывод JSON в stdout."""
import datetime
import json
import time


def main():
    import odrive

    serial = "385935803235"
    b = odrive.find_any(serial_number=serial, timeout=5)
    if b.serial_number != int(serial, 16) or b.axis0.config.can_node_id != 1:
        raise ValueError("Проверить плату")
    a = b.axis0
    c = a.controller
    data = dict(serial=serial, date=datetime.datetime.now().astimezone().isoformat(),
                gains=[c.config.pos_gain, c.config.vel_gain, c.config.vel_integrator_gain],
                kt=a.motor.config.torque_constant, mode=c.config.control_mode, samples=[])
    start = time.monotonic()
    while time.monotonic()-start < 5:
        row = dict(t=time.monotonic()-start, state=a.current_state,
                   errors=[a.error, a.motor.error, a.encoder.error, c.error],
                   goal=c.input_pos, pos=a.encoder.pos_estimate,
                   integral=c.vel_integrator_torque, iq=a.motor.current_control.Iq_measured)
        data["samples"].append(row)
        if row["state"] != 8 or any(row["errors"]) or data["mode"] != 3:
            break
        time.sleep(.015)
    print(json.dumps(data, indent=2))


if __name__ == '__main__':
    main()
