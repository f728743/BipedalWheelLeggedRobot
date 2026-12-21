import single as m
from types import SimpleNamespace as N
for case in ('stuck','move','fault'):
 clock=N(t=0.)
 m.time=N(time=lambda:clock.t,monotonic=lambda:clock.t,sleep=lambda dt:setattr(clock,'t',clock.t+dt))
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
  m.time.sleep(.008)
  iq=c.input_torque/.04
  if case=='move' and iq>.14:b.axis0.encoder.pos_estimate+=.001
  return [0,b.axis0.encoder.pos_estimate,1 if case=='fault' and iq else iq,0,24,b.axis0.current_state,0,0,0,0]
 m.read=read
 try:m.run(b,N(writerow=rows.append),1)
 except RuntimeError:assert case=='fault'
 else:assert rows[-1][0]=={'stuck':'rest250','move':'rest250'}[case]
 assert cfg.control_mode==3 and b.axis0.current_state==1 and not b.axis0.config.enable_watchdog and c.input_vel==c.input_torque==0 and b.axis0.motor.config.current_lim==15
 assert {r[0] for r in rows if r[3]}=={'pulse250'}
 assert all(r[3] in (0,.01) for r in rows)
 if case=='move':assert len([r for r in rows if r[3]])==3
