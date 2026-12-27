"""Only USB reads from the specified right Mini. Never request state changes."""
import datetime
import json
import time
from pathlib import Path


def main():
    import odrive
    from odrive.utils import backup_config

    serial = '346437783235'
    b = odrive.find_any(serial_number=serial, timeout=5)
    if b is None or b.serial_number != int(serial,16):
        raise RuntimeError('No matching board')
    a = b.axis0
    e, m, c = a.encoder, a.motor, a.controller
    ic = m.current_control
    now = datetime.datetime.now().astimezone()
    folder = Path(now.strftime('right-%Y%m%d-%H%M%S'))
    folder.mkdir()


    def sample():
        return dict(t=time.monotonic()-start, state=a.current_state,
                    errors=[a.error,m.error,e.error,c.error],vbus=b.vbus_voltage,
                    pos=e.pos_estimate,vel=e.vel_estimate,iq=ic.Iq_measured,ref=ic.Iq_setpoint,
                    integral=c.vel_integrator_torque,goal=c.input_pos,
                    input_vel=c.input_vel,input_torque=c.input_torque)


    start = time.monotonic()
    first = sample()
    print(folder,first,flush=True)
    (folder/'initial.json').write_text(json.dumps(first))
    cfg = backup_config(b)
    (folder/'backup.json').write_text(json.dumps(cfg,indent=2))
    if cfg['axis0.config.can_node_id'] != 2:
        raise RuntimeError('Unexpected CAN ID')
    meta = dict(serial=serial,date=now.isoformat(),ready=e.is_ready,calibrated=m.is_calibrated,
                fw=[b.fw_version_major,b.fw_version_minor,b.fw_version_revision],
                kp=getattr(ic,'p_gain',None),ki=getattr(ic,'i_gain',None))
    (folder/'board.json').write_text(json.dumps(meta,indent=2))
    print(meta, len(cfg), flush=True)
    with (folder/'samples.jsonl').open('x') as out:
        t0 = time.monotonic()
        while time.monotonic()-t0 < 5:
            r = sample()
            print(json.dumps(r),file=out,flush=True)
            if any(r['errors']) or r['state']!=first['state']:
                break
    print(r)

    # Separate snapshot after the main series. The fields are not simultaneous.
    from iq.diagnostics import capture
    state_before = a.current_state
    diag = dict(state_before=state_before, date=datetime.datetime.now().astimezone().isoformat(),
                **capture(a))
    (folder/'current_fields.json').write_text(json.dumps(diag,indent=2))


if __name__ == '__main__':
    main()
