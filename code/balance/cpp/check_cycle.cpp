// Проверки без ESP32 и периферии. На плате запускается только cycle::check.
#include "cycle_test.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>

namespace {
struct Scenario : cycle::Fake {
    bool sideways=false;
    unsigned match=2;
    bool burst(int16_t* v) {
        if (!Fake::burst(v)) return false;
        if (sideways) {
            v[0]=8192;
            v[1]=0;
        } else {
            v[2]=n<match ? n : match-1;
        }
        return true;
    }
};

struct Trial {
    cycle::Cycle ctrl;
    Scenario sensor;
    cycle::Result out{};
    unsigned step(int64_t time=1000) {
        int16_t v[6]={};
        int64_t sampled,finished;
        sensor.n=0;
        unsigned flags=ctrl.step(sensor,[time](){return time;},v,out,sampled,finished);
        assert(sensor.n==(flags>>13));
        if (!(flags&cycle::Active)) assert(!out.pitch && !out.velocity && !out.torque);
        return flags&8191;
    }
};
}

int main() {
    using namespace cycle;
    for (unsigned fault:cases) assert(check(fault));

    // Монтаж IMU. В покое +Y вверх, при наклоне вперёд az убывает и gx растёт.
    imu::Reference ref;
    const int16_t upright[6]={0,8192,0,30,-10,40};
    for (unsigned i=0;i<zero;++i) assert(ref.add(upright));
    assert(ref.ready());
    const double degree=std::acos(-1.)/180;
    for (int sign : {-1,1}) {
        int16_t moving[6]={0,8161,int16_t(-sign*714),int16_t(30+sign*131),-10,40};
        assert(std::abs(ref.angle(moving)-sign*5*degree)<.0001);
        assert(std::abs(ref.rate(moving)-sign*degree)<.0001);
    }

    // Сбой внутри установки нуля. Последующие 400 пакетов не снимают блокировку.
    Trial startup;
    for (unsigned i=1;i<zero;++i) assert(!startup.step());
    startup.sensor.fault=NoData;
    assert(startup.step()==(NoData|Locked));
    startup.sensor.fault=0;
    for (unsigned i=0;i<=zero;++i) assert(startup.step()==Locked);

    Trial horizontal;
    horizontal.sensor.sideways=true;
    for (unsigned i=1;i<zero;++i) assert(!horizontal.step());
    assert(horizontal.step()==(BadZero|Locked));
    assert(horizontal.step()==Locked);

    // Пара на последней попытке, затем точная граница срока чтения.
    Trial normal;
    for (unsigned i=0;i<zero;++i) assert(!normal.step());
    normal.sensor.match=7;
    assert(normal.step(period-1)==(Changed|Active));
    assert(normal.sensor.n==7 && normal.out.torque!=0);
    normal.sensor.match=2;
    assert(normal.step(period)==(Expired|Locked));
    assert(normal.step()==Locked);
    std::puts("Проверки цикла пройдены");
}
