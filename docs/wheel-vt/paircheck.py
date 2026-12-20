import time
S=['385935803235','346437783235']
def check(b,n):
 if b.serial_number!=int(S[n-1],16):raise ValueError('serial')
 a=b.axis0;c=a.controller
 info=(a.config.can_node_id,b.axis1.config.can_node_id,c.config.control_mode,c.config.input_mode,a.motor.config.direction,a.encoder.config.cpr,c.input_vel,c.input_torque,a.encoder.is_ready,a.motor.is_calibrated,c.config.circular_setpoints,a.motor.config.current_lim)
 print(n,info,flush=True)
 if info!=(n,63,3,1,1 if n==1 else -1,16384,0,0,True,True,False,15):raise ValueError('config')
def read(b):
 a=b.axis0;c=a.controller
 return [c.input_pos,a.encoder.pos_estimate,a.motor.current_control.Iq_measured,a.encoder.vel_estimate,b.vbus_voltage,a.current_state,a.error,a.encoder.error,a.motor.error,c.error]
if __name__=='__main__':
 import odrive
 for n,s in enumerate(S,1):
  b=odrive.find_any(serial_number=s,timeout=4)
  check(b,n)
  R=[]
  for _ in range(35):R.append(read(b));time.sleep(.015)
  print([(round(min(x),6),round(max(x),6)) for x in zip(*R)])
