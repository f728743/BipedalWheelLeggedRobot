"""Read-only right Mini. Never request state transitions or change settings."""
import datetime
import itertools
import json
from pathlib import Path
import time

SERIAL = '346437783235'
PERIODS = (0, 14, 30)
ORDER = ((0,14,30),(14,30,0),(30,0,14),(0,30,14),(30,14,0),(14,0,30))
COUNT = 200
assert sorted(ORDER)==sorted(itertools.permutations(PERIODS))


def status(a):
    return dict(state=a.current_state,errors=[a.error,a.motor.error,a.encoder.error,a.controller.error])


def check(r):
    if r['state']!=1 or any(r['errors']):
        raise RuntimeError('Not in error-free IDLE. No commands sent.')


def run(b, backup_config, folder):
    if b is None or b.serial_number!=int(SERIAL,16) or b.axis0.config.can_node_id!=2:
        raise RuntimeError('Unexpected device')
    a=b.axis0
    m=a.motor
    ic=m.current_control
    folder.mkdir()
    def save(name,data):
        (folder/name).write_text(json.dumps(data,indent=2))
    first=status(a)
    save('initial.json',dict(date=datetime.datetime.now().astimezone().isoformat(),
                            serial=SERIAL,node=2,axis=0,**first))
    print(folder,first,flush=True)
    check(first)
    cfg=backup_config(b)
    save('before.json',cfg)
    if len(cfg)!=307 or cfg['axis0.config.can_node_id']!=2:
        raise RuntimeError('Unexpected configuration')
    start=time.monotonic()
    with (folder/'samples.jsonl').open('x',buffering=1) as out:
        for block,order in enumerate(ORDER,1):
            for ms in order:
                for j in range(COUNT+1):
                    t=time.monotonic()
                    r=dict(block=block,ms=ms,j=j,t=t-start,**status(a))
                    if r['state']!=1 or any(r['errors']):
                        print(json.dumps(r),file=out)
                        check(r)
                    r.update(b0=m.DC_calib_phB,ib=m.current_meas_phB,b1=m.DC_calib_phB,
                             c0=m.DC_calib_phC,ic=m.current_meas_phC,c1=m.DC_calib_phC,
                             iq=ic.Iq_measured,ref=ic.Iq_setpoint,id=ic.Id_measured,
                             pos=a.encoder.pos_estimate,vbus=b.vbus_voltage,end=time.monotonic()-start)
                    print(json.dumps(r),file=out)
                    delay=t+ms*.001-time.monotonic()
                    if delay>0:
                        time.sleep(delay)
            print('block',block,round(time.monotonic()-start,2),flush=True)
    after=backup_config(b)
    last=status(a)
    save('final.json',dict(**last,matched=cfg==after))
    print(last,'matched',cfg==after)
    if cfg!=after:
        save('after.json',after)
        raise RuntimeError('Configuration changed')
    check(last)


if __name__=='__main__':
    import odrive
    from odrive.utils import backup_config
    run(odrive.find_any(serial_number=SERIAL,timeout=5),backup_config,
        Path(datetime.datetime.now().strftime('run-%Y%m%d-%H%M%S')))
