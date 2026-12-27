#pragma once
#include "cycle.hpp"

namespace cycle {
// Подмена на границе с драйвером. Запускается также на самой ESP32.
struct Fake {
    unsigned fault=0, n=0;
    bool status(uint8_t& value) {
        value=fault==NoData?0:8;
        return fault!=StatusError;
    }
    bool burst(int16_t* v) {
        ++n;
        v[0]=fault==NoPair?n%2:0;
        v[1]=fault==2?0:8192;
        v[2]=fault==4?2500:0;
        v[3]=fault==1?INT16_MIN:0;
        v[4]=v[5]=0;
        return fault!=SampleError || n!=2;
    }
};

inline bool check(unsigned fault) {
    Cycle ctrl;
    Fake sensor;
    int16_t v[6]={};
    Result out{};
    int64_t sampled,finished;
    auto run=[&](unsigned error) {
        sensor.fault=error;
        sensor.n=0;
        unsigned calls=0;
        auto clock=[&]() { return ++calls==2 && error==Expired ? period:1000u; };
        return ctrl.step(sensor,clock,v,out,sampled,finished)&8191;
    };
    for (unsigned i=0;i<zero;++i) if (run(0)!=0) return false;
    // Создаём ненулевой выход перед потерей данных.
    sensor.fault=0;
    struct Offset : Fake {
        bool burst(int16_t* v) {
            Fake::burst(v);
            v[3]=100;
            return true;
        }
    } offset;
    if ((ctrl.step(offset,[]{return 1000;},v,out,sampled,finished)&8191)!=Active
        || out.torque==0) return false;
    unsigned expected=Locked|fault;
    if (fault<=4) expected|=NoPair|4; // Все три подмены дают также скачок.
    if (fault==NoPair) expected|=Changed;
    if (run(fault)!=expected || out.torque || out.pitch || out.velocity) return false;
    for (int i=0;i<10;++i)
        if (run(0)!=Locked || out.torque || out.pitch || out.velocity) return false;
    return true;
}
constexpr unsigned cases[]={StatusError,NoData,SampleError,NoPair,1,2,4,Expired};
}
