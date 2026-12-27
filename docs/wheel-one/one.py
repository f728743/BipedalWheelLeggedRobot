from paircheck import *
from pathlib import Path
import math,csv,json,sys
def run(b,w,mode):
 if mode!=2:raise ValueError()
 a=b.axis0;c=a.controller;cfg=c.config;m=a.motor.config
 init=[read(b) for _ in range(30)]
 base=init[-1][1]
 if not all(r[5:]==[1,0,0,0,0] and abs(r[1]-base)<.001 and abs(r[3])<.6 and 23<r[4]<25.3 for r in init):raise ValueError('idle')
 if not (cfg.enable_current_mode_vel_limit and cfg.enable_overspeed_error and cfg.enable_vel_limit and not a.config.enable_watchdog and c.input_vel==c.input_torque==0 and abs(m.torque_constant-.04)<1e-6):raise ValueError('limits')
 saved=[]
 def set_checked(o,k,v):
  saved.append((o,k,getattr(o,k)))
  setattr(o,k,v)
  if not math.isclose(getattr(o,k),v,rel_tol=1e-5):raise RuntimeError(k)
 print('base',base,flush=True)
 planned=0.
 def phase(name,duration,sign):
  nonlocal planned
  start=prev=time.monotonic()
  cmd=0.
  while True:
   t=time.monotonic()
   dt=t-prev
   if dt>.075:raise RuntimeError('timing')
   planned+=dt*cmd
   prev=t
   elapsed=t-start
   ramp=max(0,min(1,elapsed/1.0,(duration-elapsed)/1.0))
   cmd=sign*(8/60)*(.5-.5*math.cos(math.pi*ramp))
   c.input_vel=cmd
   r=read(b)
   pos,iq,v,V=r[1:5]
   sv,st,iqref=c.input_vel,c.input_torque,a.motor.current_control.Iq_setpoint
   w.writerow([name,t-zero,sv,st,iqref,*r,planned])
   if not (r[5:]==[8,0,0,0,0] and abs(pos-base-planned)<.04 and -.04<pos-base<.74 and abs(iq)<.8 and abs(iqref)<.55 and abs(v)<.8 and 23<V<25.3 and abs(sv-cmd)<1e-6 and st==0 and time.monotonic()-t<.065):
    raise RuntimeError(name,r,iqref,planned,pos-base)
   if name=='zero' and abs(pos-base)>.001:raise RuntimeError('zero drift')
   a.watchdog_feed()
   if elapsed>=duration:break
   time.sleep(.005)
 try:
  set_checked(m,'current_lim',.6)
  set_checked(m,'torque_lim',.012)
  set_checked(cfg,'vel_limit',.8)
  set_checked(cfg,'control_mode',mode)
  c.vel_integrator_torque=0
  set_checked(a.config,'watchdog_timeout',.2)
  a.watchdog_feed()
  set_checked(a.config,'enable_watchdog',True)
  if not(a.current_state==1 and a.error==0 and c.vel_integrator_torque==0 and c.input_vel==0 and c.input_torque==0 and abs(a.encoder.pos_estimate-base)<.001):raise RuntimeError('arming')
  a.watchdog_feed()
  zero=time.monotonic()
  a.requested_state=8
  time.sleep(.018)
  phase('zero',.24,0)
  phase('forward',3.,1)
  phase('pause',.5,0)
  phase('reverse',3.,-1)
  phase('release',.4,0)
 finally:
  a.requested_state=1
  c.input_vel=0
  c.input_torque=0
  time.sleep(.04)
  if a.current_state!=1:raise RuntimeError('IDLE not confirmed')
  print('IDLE',read(b),flush=True)
  for o,k,v in reversed(saved):setattr(o,k,v)
if __name__=='__main__':
 import odrive
 from odrive.utils import backup_config
 mode=2
 b=odrive.find_any(serial_number=S[0],timeout=4)
 check(b,1)
 ref=json.loads(Path('outputs/One-before.json').read_text())
 if backup_config(b)!=ref:raise ValueError('configuration')
 with open('outputs/One.csv','x',buffering=1) as f:
  w=csv.writer(f);w.writerow('phase,t,input_vel,input_torque,iq_ref,old_pos,pos,iq,vel,vbus,state,axis_error,encoder_error,motor_error,controller_error,planned'.split(','))
  try:run(b,w,mode)
  finally:
   print('last',read(b),'config matches',backup_config(b)==ref)
