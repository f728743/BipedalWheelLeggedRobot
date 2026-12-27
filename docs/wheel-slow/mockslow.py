import slow as m
from types import SimpleNamespace as N
for fail in ['forward','reverse','none']:
 clock=N(t=0.)
 m.time=N(monotonic=lambda:clock.t,sleep=lambda dt:setattr(clock,'t',clock.t+dt))
 rows=[]
 cfg=N(enable_current_mode_vel_limit=True,enable_overspeed_error=True,enable_vel_limit=True,vel_limit=120,control_mode=3)
 c=N(config=cfg,input_torque=0,input_vel=0)
 class Axis:
  config=N(enable_watchdog=False,watchdog_timeout=0)
  controller=c;error=0;encoder=N(pos_estimate=0)
  motor=N(config=N(current_lim=15,torque_lim=float('inf'),torque_constant=.04),current_control=N(Iq_setpoint=0))
  requested_state=1
  current_state=property(lambda a:a.requested_state)
  def watchdog_feed(self):pass
 b=N(axis0=Axis())
 def read(b):
  v=c.input_vel
  m.time.sleep(.008)
  b.axis0.encoder.pos_estimate+=v*.013
  trip=(fail=='forward' and v>.15) or (fail=='reverse' and v<-.15)
  return [0,b.axis0.encoder.pos_estimate,1 if trip else 0,v,24,b.axis0.current_state,0,0,0,0]
 m.read=read
 try:m.run(b,N(writerow=rows.append),2)
 except RuntimeError:assert rows[-1][0]==fail
 else:assert fail=='none' and abs(rows[-1][6])<.001 and .69<max(r[6] for r in rows)<.7
 assert cfg.control_mode==3 and b.axis0.current_state==1 and not b.axis0.config.enable_watchdog and c.input_vel==c.input_torque==0 and b.axis0.motor.config.current_lim==15
