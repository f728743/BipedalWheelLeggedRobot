#pragma once
#include "tilt.hpp"
#include "force.hpp"

namespace imu {
struct Response {
    double raw,clean,fused,rate,uRaw,uClean,uFused;
};

class Comparison {
    using Controller=balance::Force;
    Controller first{balance::Pack::Tattu,balance::Input::Encoder};
    Controller checked{balance::Pack::Tattu,balance::Input::Encoder};
    Controller filtered{balance::Pack::Tattu,balance::Input::Encoder};
    Tilt tilt;
    Reference ref;
    bool failed=false;
    static double command(Controller& ctrl,double angle,double rate) {
        balance::Output out;
        if (!ctrl.update({0,angle,0,rate,2},.096,out)) return NAN;
        return out.torque;
    }
public:
    enum Status { Initial, Ok, Refused };
    // После пропуска нужна новая инициализация. Плохой отсчёт не поступает в LQR.
    Status step(const int16_t* raw,const int16_t* accepted,bool valid,Response& r) {
        r={};
        if (failed || !valid || faults(accepted,nullptr)) {
            failed=true;
            return Refused;
        }
        if (ref.n<400) {
            ref.add(accepted);
            return Initial;
        }
        if (!ref.ready()) return Refused;
        r.raw=ref.angle(raw);
        r.clean=ref.angle(accepted);
        r.rate=ref.rate(accepted);
        r.fused=tilt.update(r.clean,r.rate,nearGravity(accepted));
        // Первая ветвь только для сравнения, все выходы остаются в памяти.
        r.uRaw=command(first,r.raw,ref.rate(raw));
        r.uClean=command(checked,r.clean,r.rate);
        r.uFused=command(filtered,r.fused,r.rate);
        return Ok;
    }
};
}
