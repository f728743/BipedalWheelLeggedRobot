from coast import delta
from math import pi,copysign
for loss in [None,.2,.4,.7]:
 peaks=[]
 for j in [5e-5,2e-4,5e-4]:
  for static in [.002,.006,.01]:
   for ratio in [.25,.75]:
    x=v=cmd=peak=0;integ=0;idle=False
    for i in range(16000):
     t=i/8000
     if loss and t>=loss:idle=idle or t>=loss+.2
     elif i%112==0:
      idle=idle or x>=.003 or x<=-.0015 or abs(x-cmd)>=.003 or abs(v)>=.65 or t>=.8
      if not idle:cmd=delta(t)
     err=30*(cmd-x)-v
     torque=0 if idle else max(-.009,min(.009,.02*err+integ))
     integ+=.2*err/8000
     if v!=0 or abs(torque)>static:
      w=v+(torque-copysign(static*ratio,v or torque))/(2*pi*j*8000)
      v=0 if w*v<0 else w
     x+=v/8000;peak=max(peak,abs(x))
    peaks.append(peak*360)
 print(loss,min(peaks),max(peaks))
