#pragma once
#include "guard.hpp"
#include <cmath>

namespace imu {
// Монтаж 30.12.2026, см. ../pitch/README.md. +Y вверх, наклон вперёд вокруг +X.
// Ноль относительно первых 400 принятых пакетов. Порядок ax, ay, az, gx, gy, gz.
struct Reference {
    double y=0,z=0,gx=0;
    unsigned n=0;
    bool add(const int16_t* v) {
        if (faults(v,nullptr) || n>=400) return false;
        y+=v[1]/400.;
        z+=v[2]/400.;
        gx+=v[3]/400.;
        ++n;
        return true;
    }
    bool ready() const { return n==400 && y>6144 && y<10240; }
    double angle(const int16_t* v) const {
        return std::atan2(z*v[1]-y*v[2],y*v[1]+z*v[2]);
    }
    double rate(const int16_t* v) const {
        return (v[3]-gx)*(250./32768.)*(3.141592653589793/180.);
    }
};

class Tilt {
    double position=0,previousRate=0;
    bool started=false;
public:
    double update(double angle,double rate,bool gravity) {
        if (!started) {
            position=angle;
            started=true;
        } else {
            constexpr double dt=.005, tau=.25;
            position+=.5*dt*(previousRate+rate);
            if (gravity) {
                double d=angle-position;
                position+=dt/(tau+dt)*std::atan2(std::sin(d),std::cos(d));
            }
        }
        previousRate=rate;
        return position;
    }
};

inline bool nearGravity(const int16_t* v) {
    double g2=0;
    for (int i=0;i<3;++i) g2+=double(v[i])*v[i];
    return g2>=.9*.9*8192*8192 && g2<=1.1*1.1*8192*8192;
}
}
