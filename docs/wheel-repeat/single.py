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

from pathlib import Path
import math,csv,json,sys
def run(b,w,mode):
 if mode!=1:raise ValueError()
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
 def phase(name,duration,cmd):
  samples=[]
  start=time.monotonic()
  while True:
   t=time.monotonic()
   r=read(b)
   pos,iq,v,V=r[1:5]
   sv,st,iqref=c.input_vel,c.input_torque,a.motor.current_control.Iq_setpoint
   w.writerow([name,t-zero,sv,st,iqref,*r])
   if not (r[5:]==[8,0,0,0,0] and abs(pos-base)<.04 and abs(iq)<.8 and abs(iqref)<.55 and abs(v)<.8 and 23<V<25.3 and abs(sv-(cmd if mode==2 else 0))<1e-6 and abs(st-(cmd if mode==1 else 0))<1e-6 and time.monotonic()-t<.065 and time.monotonic()-start<duration+.085):
    raise RuntimeError(name,r,iqref)
   if name=='zero' and abs(pos-base)>.001:raise RuntimeError('zero drift')
   samples.append(pos)
   if name.startswith('pulse'):
    if pos-origin<-.0015:raise RuntimeError('reverse')
    if pos-origin>=.003 or pos-base>=.006:break
   if time.monotonic()-start>=duration-(.015 if name.startswith('pulse') else 0):break
   a.watchdog_feed()
   time.sleep(.005)
  return samples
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
  print('base',base,flush=True)
  rest=phase('zero',.35,0)
  for ma in (250,):
   tail=rest[-10:]
   if len(tail)<10 or max(tail)-min(tail)>.0009:raise RuntimeError('unstable')
   origin=sum(tail)/len(tail)
   if abs(origin-base)>.003:break
   cmd=ma*.00004
   a.watchdog_feed()
   print("pulse",time.time(),flush=True)
   c.input_torque=cmd
   trace=phase('pulse'+str(ma),.15,cmd)
   c.input_torque=0
   rest=phase('rest'+str(ma),.45,0)
   peak=max(trace+rest)-origin
   print(ma,origin,peak*360,flush=True)
   if peak>=.003 or min(rest)-origin<-.0015 or max(rest)-base>=.006:break
 finally:
  try:c.input_torque=0
  finally:a.requested_state=1
  c.input_vel=0
  time.sleep(.04)
  if a.current_state!=1:raise RuntimeError('IDLE not confirmed')
  print('IDLE',read(b),flush=True)
  for o,k,v in reversed(saved):setattr(o,k,v)

if __name__=='__main__':
 if sys.argv[1:]!=['--single-250']:raise SystemExit('Требуется явный запуск одной пробы')
 import odrive
 from odrive.utils import backup_config
 root=Path(__file__).resolve().parent
 ref=json.loads((root.parent/'wheel-hold/Hold-config.json').read_text())
 b=odrive.find_any(serial_number=S[0],timeout=5)
 if b.serial_number!=int(S[0],16):raise ValueError('serial')
 a=b.axis0
 print('initial',read(b),flush=True)
 check(b,1)
 cfg=backup_config(b)
 if cfg!=ref:raise ValueError('configuration changed')
 with (root/'Before.json').open('x') as f:json.dump(cfg,f,indent=2,sort_keys=True)
 with (root/'Single.csv').open('x',buffering=1) as f:
  w=csv.writer(f,lineterminator='\n')
  w.writerow('phase,t,input_vel,input_torque,iq_ref,old_pos,pos,iq,vel,vbus,state,axis_error,encoder_error,motor_error,controller_error'.split(','))
  for i in range(5,0,-1):
   print(i,flush=True)
   time.sleep(1)
  check(b,1)
  if backup_config(b)!=cfg:raise RuntimeError('config')
  R=[read(b) for _ in range(30)]
  state=R[0][5]
  if state not in (1,8) or not all(r[5:]==[state,0,0,0,0] and abs(r[1]-R[0][1])<.001 and (state==1 or abs(r[0]-r[1])<.001) and abs(r[2])<.6 and abs(r[3])<.6 and 23<r[4]<25.3 for r in R):raise RuntimeError('preflight',R[-1])
  if state==8:
   a.requested_state=1
   time.sleep(.25)
  print('before',read(b),flush=True)
  try:run(b,w,1)
  finally:
   last=read(b)
   print('last',last,'commands',a.controller.input_vel,a.controller.input_torque,flush=True)
   print('config matches',backup_config(b)==cfg)
