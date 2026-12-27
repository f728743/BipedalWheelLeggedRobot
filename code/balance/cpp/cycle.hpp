#pragma once
#include "force.hpp"
#include "tilt.hpp"
#include <cstring>

namespace cycle {
constexpr unsigned period=5000, zero=400, count=zero+100000;
enum Flag : uint16_t {
    NoData=8, Changed=16, Locked=32, StatusError=64, SampleError=128,
    NoPair=256, BadZero=512, Expired=1024, Invalid=2048, Active=4096
};
struct Result {
    double pitch, velocity, torque;
};

class Cycle {
    imu::Reference ref;
    imu::Tilt tilt;
    balance::Force force{balance::Pack::Tattu,balance::Input::Encoder};
    int16_t prev[6]={};
    bool locked=false;

    template<class Sensor>
    unsigned acquire(Sensor& sensor,int16_t* v,unsigned& reads) {
        uint8_t status=0;
        if (!sensor.status(status)) return StatusError;
        if (!(status&8)) return NoData;
        int16_t last[6];
        unsigned flags=0;
        while (reads<7) {
            ++reads;
            if (!sensor.burst(v)) return flags|SampleError;
            if (reads>1) {
                if (std::memcmp(last,v,sizeof(last))) flags|=Changed;
                else {
                    unsigned bad=imu::faults(v,ref.n?prev:nullptr);
                    if (!bad) return flags;
                    flags|=bad;
                }
            }
            std::memcpy(last,v,sizeof(last));
        }
        return flags|NoPair;
    }

    unsigned compute(const int16_t* v,Result& out) {
        std::memcpy(prev,v,sizeof(prev));
        if (ref.n<zero) {
            if (!ref.add(v) || (ref.n==zero && !ref.ready())) return BadZero;
            return 0;
        }
        double w=ref.rate(v);
        double p=tilt.update(ref.angle(v),w,imu::nearGravity(v));
        balance::Output state;
        // Неподвижный модельный энкодер с задержкой 10 мс.
        if (!force.update({0,p,0,w,2},.096,state) || !std::isfinite(state.torque)
            || !std::isfinite(state.velocity) || !std::isfinite(state.position)
            || !std::isfinite(state.force) || !std::isfinite(state.angle)) return Invalid;
        out={p,state.velocity,state.torque};
        return Active;
    }

public:
    // После отказа продолжаем журнал, но не обновляем фильтр и Force.
    template<class Sensor, class Clock>
    unsigned step(Sensor& sensor,Clock elapsed,int16_t* v,Result& out,
                  int64_t& sampled,int64_t& finished) {
        out={};
        unsigned reads=0;
        unsigned flags=acquire(sensor,v,reads);
        sampled=elapsed();
        if (!locked && sampled<period && !(flags&(StatusError|NoData|SampleError|NoPair)))
            flags|=compute(v,out);
        finished=elapsed();
        if (finished>=period) flags|=Expired;
        if (flags&(StatusError|NoData|SampleError|NoPair|BadZero|Expired|Invalid))
            locked=true;
        if (locked) {
            flags=(flags&~Active)|Locked;
            out={};
        }
        return flags|(reads<<13);
    }
};
}
