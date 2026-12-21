"""Attended right Mini, read only. Requires existing error-free IDLE."""
import datetime
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from collect import SERIAL, status, check

PERIOD = .025
N = 160
ORDER = ((0,16,32),(16,32,0),(32,0,16),(0,32,16),(32,16,0),(16,0,32))


def wait_until(target):
    while True:
        remaining = target-time.monotonic()
        if remaining <= 0:
            return
        if remaining > .001:
            time.sleep(min(.003, remaining-.0008))


def run(b, backup, folder):
    if b is None or b.serial_number!=int(SERIAL,16) or b.axis0.config.can_node_id!=2:
        raise RuntimeError('Unexpected device')
    a=b.axis0
    m=a.motor
    folder.mkdir()
    def save(name,data):
        (folder/name).write_text(json.dumps(data,indent=2))
    first=status(a)
    save('initial.json',dict(date=datetime.datetime.now().astimezone().isoformat(),
                            serial=SERIAL,node=2,axis=0,**first))
    print(folder,first,flush=True)
    check(first)
    cfg=backup(b)
    save('before.json',cfg)
    if len(cfg)!=307 or cfg['axis0.config.can_node_id']!=2:
        raise RuntimeError('Unexpected configuration')
    start=time.monotonic()
    index=0
    with (folder/'samples.jsonl').open('x',buffering=1) as out:
        for block,order in enumerate(ORDER,1):
            for extra in order:
                for j in range(N+1):
                    target=start+index*PERIOD
                    index+=1
                    wait_until(target)
                    t=time.monotonic()
                    r=dict(block=block,extra=extra,j=j,t=t-start,**status(a))
                    if r['state']!=1 or any(r['errors']) or t-target>PERIOD:
                        print(json.dumps(r),file=out)
                        check(r)
                        raise RuntimeError('Missed full period')
                    for p in 'bc':
                        r[p+'0']=getattr(m,'DC_calib_ph'+p.upper())
                        r[p+'t']=time.monotonic()-start
                        r['i'+p]=getattr(m,'current_meas_ph'+p.upper())
                        r[p+'end']=time.monotonic()-start
                        r[p+'1']=getattr(m,'DC_calib_ph'+p.upper())
                    r.update(vbus=b.vbus_voltage,pos=a.encoder.pos_estimate,
                             iq=m.current_control.Iq_measured,ref=m.current_control.Iq_setpoint,
                             id=m.current_control.Id_measured)
                    r['base_end']=time.monotonic()-start
                    count=0
                    for _ in range(extra):
                        if time.monotonic()>=target+PERIOD-.002:
                            break
                        _value=b.vbus_voltage
                        count+=1
                    r.update(count=count,end=time.monotonic()-start)
                    print(json.dumps(r),file=out)
            print('block',block,round(time.monotonic()-start,2),flush=True)
    after=backup(b)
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
