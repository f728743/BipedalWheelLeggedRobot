from paircheck import *
from pathlib import Path
import math,csv,json
def trial(b,w):
 a=b.axis0
 c=a.controller
 cfg=c.config
 v0,i0=cfg.vel_gain,cfg.vel_integrator_gain
 if not(abs(i0-.2)<1e-6 and abs(v0-.02)<1e-7 and cfg.pos_gain==30):raise ValueError('baseline')
 start=time.monotonic()
 def sample(name):
  t=time.monotonic()
  r=read(b)
  w.writerow([name,time.monotonic()-start,*r])
  u,p,iq,v,V=r[:5]
  if r[5:]!=[8,0,0,0,0] or not(abs(iq)<1 and abs(v)<1 and 23<V<25.3 and time.monotonic()-t<.15):
   raise RuntimeError(name,r)
  return u,p
 base=c.input_pos
 if abs(base+.17844773828983307)>1e-7 or not abs(c.pos_setpoint-base)<.00001: raise ValueError('position')
 try:
  for i in range(45):
   time.sleep(.017)
   u,p=sample('initial')
   if not(u==base and abs(p-base)<.001):raise RuntimeError('initial hold')
  cfg.vel_integrator_gain=.1
  if not abs(cfg.vel_integrator_gain-.1)<1e-6:raise RuntimeError('Ki')
  for i in range(45):
   time.sleep(.017)
   u,p=sample('ki')
   if not(u==base and abs(p-base)<.001):raise RuntimeError('ki hold')
  cfg.vel_gain=.04
  if not(abs(cfg.vel_gain-.04)<1e-7 and abs(c.pos_setpoint-base)<.00001):raise RuntimeError('gain')
  last=base
  for phase,n in [('before',105),('out',48),('hold',48),('back',48),('settle',72),('after',120)]:
   for j in range(1,n+1):
    if phase in ('out','back'):
     x=.0015*(1-math.cos(math.pi*j/n))
     last=base+(x if phase=='out' else .003-x)
     c.input_pos=last
    time.sleep(.017)
    u,p=sample(phase)
    limit=.001 if phase in ('before','after') else .0035
    if not(abs(u-last)<.00001 and abs(p-u)<limit and abs(p-base)<.006):raise RuntimeError(phase,u,p)
 finally:
  a.requested_state=1
  time.sleep(.1)
  if a.current_state!=1:raise RuntimeError('IDLE not confirmed')
  cfg.vel_gain=v0
  cfg.vel_integrator_gain=i0
  print('IDLE',read(b),flush=True)
if __name__=='__main__':
 import odrive
 from odrive.utils import backup_config
 b=odrive.find_any(serial_number=S[0],timeout=4)
 check(b,1)
 ref=json.loads(Path('outputs/V40-I10-restart-before.json').read_text())
 if backup_config(b)!=ref:raise RuntimeError('preflight')
 with open('outputs/V40-I10-restart.csv','x',buffering=1) as f:
  w=csv.writer(f);w.writerow('phase,t,target,pos,iq,vel,vbus,state,axis_error,encoder_error,motor_error,controller_error'.split(','))
  try:trial(b,w)
  finally:print('last',read(b),'config matches',backup_config(b)==ref)
