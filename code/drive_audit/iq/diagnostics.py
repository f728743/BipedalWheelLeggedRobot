"""Optional telemetry for read_left.py. No writes, state requests or USB discovery."""
import time


def capture(axis):
    motor = axis.motor
    result = {}
    start = time.monotonic()
    for prefix,obj,keys in [
        ('motor',motor,('phase_current_rev_gain','DC_calib_phB','DC_calib_phC',
                        'current_meas_phB','current_meas_phC')),
        ('current_control',motor.current_control,('I_measured_report_filter_k',
                'max_allowed_current','overcurrent_trip_level','Id_measured',
                'Iq_measured','Iq_setpoint'))]:
        for key in keys:
            t = time.monotonic()-start
            value = getattr(obj,key,None)
            result[prefix+'.'+key] = dict(t=t,value=value,end=time.monotonic()-start)
    return dict(state_after=axis.current_state,readings=result)
