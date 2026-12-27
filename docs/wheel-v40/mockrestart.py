import v40restart as m
from types import SimpleNamespace as N
m.time.sleep=lambda s:None
for fail in (50,225,None):
 rows=[]
 cfg=N(vel_integrator_gain=.2,pos_gain=30,vel_gain=.02)
 base=-.17844773828983307
 c=N(config=cfg,input_pos=base,pos_setpoint=base)
 class Axis:
  controller=c
  requested_state=8
  current_state=property(lambda a:a.requested_state)
 b=N(axis0=Axis())
 m.read=lambda b:[c.input_pos,c.input_pos+(.004 if fail==len(rows) else 0),0,0,24,b.axis0.current_state,0,0,0,0]
 try:m.trial(b,N(writerow=rows.append))
 except RuntimeError:assert fail and len(rows)==fail+1
 else:assert fail is None and len(rows)==531 and abs(c.input_pos-base)<1e-7
 assert cfg.vel_integrator_gain==.2 and cfg.vel_gain==.02 and b.axis0.current_state==1
 print(len(rows))
