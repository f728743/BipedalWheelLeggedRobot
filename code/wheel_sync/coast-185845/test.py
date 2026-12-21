from types import SimpleNamespace as N
import coast as m
for case in ('ok','over','drift','delay','reverse','no_idle'):
    rows=[]
    def clock():
        timer.t+=.0006
        return timer.t
    def sleep(sec):timer.t+=sec
    timer=N(t=0,sleep=sleep)
    m.time=timer
    class Axis:
        def watchdog_feed(self):pass
        current_state=1
        config=N(enable_watchdog=False,watchdog_timeout=0)
        controller=N(input_vel=0,input_pos=.037,input_torque=0,error=0,vel_integrator_torque=.0034,config=N(vel_limit=120))
        motor=N(config=N(current_lim=15,torque_lim=float('inf')),current_control=N(Iq_measured=0,Iq_setpoint=0),error=0)
        encoder=N(pos_estimate=-.072,vel_estimate=0,error=0)
        error=0
        def request(self,s):
            if s==8:assert self.controller.input_pos==-.072 and self.controller.vel_integrator_torque==0
            if s==1 and case=='no_idle':return
            self.current_state=s
        requested_state=property(fset=request)
    a=Axis()
    def log(**r):
        rows.append(r)
        if r.get('phase')=='active' and r['t']>3.1:
            if case=='over':a.motor.current_control.Iq_measured=.7
            if case=='drift':a.encoder.pos_estimate+=.004
            if case=='reverse':a.encoder.pos_estimate-=.002
            if case=='delay':sleep(.07)
    try:m.trial(N(axis0=a,vbus_voltage=24),clock,log,-.072)
    except RuntimeError as e:
        assert case!='ok'
        print(case,e)
    else: assert case=='ok'
    i=next(i for i,v in enumerate(rows) if v.get('event')=='idle_request')
    assert rows[i+1]['t']-rows[i]['end']<.002
    if case!='no_idle':
        assert a.current_state==1 and not a.config.enable_watchdog and a.motor.config.current_lim==15
    else:assert a.config.enable_watchdog and a.motor.config.current_lim==.6
print('6 cases OK')
