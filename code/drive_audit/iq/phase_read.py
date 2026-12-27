"""Read-only, bounded sampling of the left Mini. No requested states."""
import datetime
import json
from pathlib import Path
import time


def main():
    import odrive

    import sys

    right = sys.argv[1:]==['--right-idle']
    if sys.argv[1:] and not right:
        raise SystemExit('Unknown board')
    serial = '346437783235' if right else '385935803235'
    b = odrive.find_any(serial_number=serial, timeout=5)
    if b is None or b.serial_number != int(serial,16) or b.axis0.config.can_node_id != (2 if right else 1):
        raise RuntimeError('Unexpected device')
    a = b.axis0
    m = a.motor
    ic = m.current_control
    now = datetime.datetime.now().astimezone()
    dest = Path(('right-' if right else '') + now.strftime('phases-%Y%m%d-%H%M%S.jsonl'))
    with dest.open('x', buffering=1) as out:
        print(json.dumps(dict(date=now.isoformat(),serial=serial,axis=0)),file=out)
        start = time.monotonic()
        count = 0
        while time.monotonic()-start < 5:
            r = dict(t=time.monotonic()-start,state=a.current_state,
                     errors=[a.error,m.error,a.encoder.error,a.controller.error],
                     b0=m.DC_calib_phB,ib=m.current_meas_phB,b1=m.DC_calib_phB,
                     c0=m.DC_calib_phC,ic=m.current_meas_phC,c1=m.DC_calib_phC,
                     iq=ic.Iq_measured,ref=ic.Iq_setpoint,id=ic.Id_measured,
                     pos=a.encoder.pos_estimate,vbus=b.vbus_voltage,end=time.monotonic()-start)
            print(json.dumps(r),file=out)
            count += 1
            if any(r['errors']) or r['state'] not in ((1,) if right else (1,8)):
                break
    print(dest,count,r)


if __name__ == '__main__':
    main()
