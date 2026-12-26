// Автономное воспроизведение. Никаких обращений к CAN, IMU или приводам.
#include "force.hpp"
#include "build/single.hpp"
#include <Arduino.h>
#include <esp_timer.h>

namespace {
struct Row {
    double x,p,v,w,held;
    bool fresh;
    double command,applied,angle,position,velocity,force;
};
#include "build/records.inc"

template<typename Real, typename Controller, typename Receiver, typename Input,
         typename Result, typename Pack, typename Mode>
void replay(int id, const Row (&data)[1000], Pack pack, Mode mode, unsigned age) {
    Controller ctrl(pack,mode);
    Receiver backup(pack,mode);
    double error[6]={};
    int64_t total=0, peak=0, late=0, maxPeriodError=0, previous=0;
    unsigned misses=0, over=0;
    const int64_t start=esp_timer_get_time()+5000;
    for (int i=0;i<1000;++i) {
        const Row& r=data[i];
        Input s{Real(r.x),Real(r.p),Real(r.v),Real(r.w),age};
        const Real held=Real(r.held),cap=Real(.3);
        const bool fresh=r.fresh;
        Result o;
        const int64_t due=start+5000LL*i;
        // Один такт ожидания для планировщика, затем ожидание по монотонным часам.
        if (due-esp_timer_get_time()>2000) delay(1);
        while (esp_timer_get_time()<due) {}
        const int64_t begin=esp_timer_get_time();
        bool valid=ctrl.update(s,cap,o);
        Real u=backup.update(fresh,held,s,cap);
        const int64_t end=esp_timer_get_time();
        const int64_t cost=end-begin;
        if (!valid) { Serial.println("INVALID"); return; }
        if (i) maxPeriodError=std::max(maxPeriodError,int64_t(llabs(begin-previous-5000)));
        previous=begin;
        late=std::max(late,begin-due);
        peak=std::max(peak,cost);
        total+=cost;
        misses+=end>due+5000;
        over+=cost>1000;
        const double diff[]={o.torque-r.command,u-r.applied,o.angle-r.angle,
                             o.position-r.position,o.velocity-r.velocity,o.force-r.force};
        for (int j=0;j<6;++j) {
            if (!std::isfinite(diff[j])) { Serial.println("NONFINITE"); return; }
            error[j]=std::max(error[j],std::abs(diff[j]));
        }
    }
    Serial.printf("%d,%u,1000,%.3f,%lld,%lld,%lld,%u,%u",id,unsigned(sizeof(Real)*8),
                  total/1000.,peak,late,maxPeriodError,over,misses);
    for (auto e:error) Serial.printf(",%.12g",e);
    Serial.println();
    Serial.flush();
}

template<typename Real, typename Controller, typename Receiver, typename Input,
         typename Result, typename Pack, typename Mode>
void suite() {
    auto run=replay<Real,Controller,Receiver,Input,Result,Pack,Mode>;
    run(0,data0,Pack::Tattu,Mode::Exact,0);
    run(1,data1,Pack::Molicel,Mode::Exact,0);
    run(2,data2,Pack::Tattu,Mode::Encoder,2);
    run(3,data3,Pack::Molicel,Mode::Encoder,2);
}
}

void setup() {
    Serial.begin(115200);
}
void loop() {
    delay(10);
    if (Serial.read()!='R') return;
    Serial.println("case_id,bits,ticks,mean_us,max_us,late_us,period_error_us,over_1ms,misses,command_Nm,applied_Nm,angle_rad,x_m,v_mps,force_N");
    suite<double,balance::Force,balance::Backup,balance::Measurement,balance::Output,balance::Pack,balance::Input>();
    suite<float,single::Force,single::Backup,single::Measurement,single::Output,single::Pack,single::Input>();
    Serial.println("DONE");
}
