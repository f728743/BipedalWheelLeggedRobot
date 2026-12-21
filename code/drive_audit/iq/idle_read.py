"""Attended wheel Mini only. The only device write is a request for IDLE."""
import datetime
import json
from pathlib import Path
import sys
import time


BOARDS = {'385935803235': (1, 1), '346437783235': (2, -1)}


def run(b, backup_config, folder, serial='385935803235', expected=None):
    node, direction = BOARDS[serial]
    if b is None or b.serial_number != int(serial,16) or b.axis0.config.can_node_id != node:
        raise RuntimeError('Unexpected device')
    a = b.axis0
    m, c = a.motor, a.controller
    ic = m.current_control
    folder.mkdir()
    start = time.monotonic()

    def status():
        return dict(t=time.monotonic()-start,state=a.current_state,
                    errors=[a.error,m.error,a.encoder.error,c.error],
                    pos=a.encoder.pos_estimate,vel=a.encoder.vel_estimate,
                    goal=c.input_pos,input_vel=c.input_vel,input_torque=c.input_torque,
                    vbus=b.vbus_voltage)

    def save(name,data):
        (folder/name).write_text(json.dumps(data,indent=2))

    initial = status()
    save('initial.json',dict(serial=serial,date=datetime.datetime.now().astimezone().isoformat(),
                             axis=0,**initial))
    print(folder,initial,flush=True)
    cfg = backup_config(b)
    save('before.json',cfg)
    if len(cfg)!=307 or cfg['axis0.config.can_node_id']!=node or cfg['axis0.motor.config.direction']!=direction:
        raise RuntimeError('Unexpected configuration')
    if expected is not None and cfg != expected:
        raise RuntimeError('Configuration changed since preflight')
    if initial['state'] not in (1,8) or a.current_state!=initial['state']:
        raise RuntimeError('Unexpected state')
    if initial['state']==8:
        a.requested_state=1
    time.sleep(.12)
    stopped = status()
    save('released.json',stopped)
    print(stopped,flush=True)
    if stopped['state']!=1 or any(stopped['errors']) or any(initial['errors']):
        raise RuntimeError('Inspect saved status')
    with (folder/'samples.jsonl').open('x', buffering=1) as out:
        t0=time.monotonic()
        while time.monotonic()-t0<6:
            r = dict(t=time.monotonic()-start,state=a.current_state,
                     errors=[a.error,m.error,a.encoder.error,c.error],
                     b0=m.DC_calib_phB,ib=m.current_meas_phB,b1=m.DC_calib_phB,
                     c0=m.DC_calib_phC,ic=m.current_meas_phC,c1=m.DC_calib_phC,
                     iq=ic.Iq_measured,ref=ic.Iq_setpoint,id=ic.Id_measured,
                     pos=a.encoder.pos_estimate,vbus=b.vbus_voltage,end=time.monotonic()-start)
            print(json.dumps(r),file=out)
            if any(r['errors']) or r['state']!=1:
                break
    after = backup_config(b)
    save('after.json',after)
    final = status()
    save('final.json',final)
    print(final,'same',after==cfg)
    if after!=cfg or any(final['errors']) or final['state']!=1 or any(r['errors']) or r['state']!=1:
        raise RuntimeError('Inspect logs')


if __name__=='__main__' and sys.argv[1:]==['--attended-idle']:
    import odrive
    from odrive.utils import backup_config
    run(odrive.find_any(serial_number='385935803235',timeout=5),backup_config,
        Path(datetime.datetime.now().strftime('idle-%Y%m%d-%H%M%S')))
