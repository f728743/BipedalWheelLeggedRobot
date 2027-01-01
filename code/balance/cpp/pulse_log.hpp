#pragma once
#include "recorder.hpp"

namespace telemetry {
// TP1 дополняет TC1. Счётчик работает непрерывно, без прерываний на фронтах.
constexpr int pulseLimit=30000;
constexpr uint16_t unavailable=0xffff;
constexpr unsigned windowUs=2000;
struct WireFault {
    uint8_t reg, stage, result, expected;
    bool fail(uint8_t r,uint8_t s,size_t value,size_t n) {
        *this={r,s,uint8_t(value),uint8_t(n)};
        return false;
    }
};
struct Pulse {
    uint64_t beforeUs,afterUs,windowEndUs;
    uint16_t before,after,windowEnd,reserved;
    WireFault wire;
    uint32_t tick;
};
struct PulseEnd {
    uint32_t tag,count,listen,crc;
};
static_assert(sizeof(Pulse)==40 && sizeof(PulseEnd)==16,"TP1");
constexpr size_t pulseBytes=slots*sizeof(Pulse)+sizeof(PulseEnd);

// Один и тот же путь Wire проверяется с подменным bus на Mac.
template<class Bus>
bool readRegister(Bus& bus,uint8_t address,uint8_t reg,uint8_t* buf,size_t n,WireFault& fault) {
    bus.beginTransmission(address);
    const auto written=bus.write(reg);
    if (written!=1) {
        bus.endTransmission(true); // освобождаем блокировку Wire без записи регистра
        return fault.fail(reg,1,written,1);
    }
    const auto code=bus.endTransmission(false);
    if (code) return fault.fail(reg,2,code,0);
    const auto got=bus.requestFrom(address,n);
    if (got!=n) return fault.fail(reg,3,got,n);
    const auto copied=bus.readBytes(buf,n);
    return copied==n || fault.fail(reg,4,copied,n);
}

template<class Bus,class Counter>
struct PulseSensor {
    Bus& bus;
    Counter& counter;
    Pulse& p;
    bool status(uint8_t& value) {
        p.before=counter.sample(p.beforeUs);
        return readRegister(bus,0x69,0x2d,&value,1,p.wire);
    }
    bool burst(int16_t* v) {
        uint8_t b[12];
        if (!readRegister(bus,0x69,0x1f,b,12,p.wire)) return false;
        for (int j=0;j<6;++j) v[j]=int16_t((uint16_t(b[2*j])<<8)|b[2*j+1]);
        return true;
    }
};

struct PulseLog {
    Pulse* rows;
    const bool listen;
    unsigned count=0;
    PulseLog(Pulse* buffer,bool twai):rows(buffer),listen(twai) {}

    template<class Bus,class Counter,class Clock,class Snapshot,class Crc>
    void step(Recorder& recorder,uint64_t origin,Bus& bus,Counter& counter,
              Clock clock,Snapshot snapshot,Crc crc) {
        Pulse p{};
        PulseSensor<Bus,Counter> sensor{bus,counter,p};
        bool sampled=false;
        recorder.step(origin,sensor,clock,[&](Can& can) {
            sampled=true;
            p.after=counter.sample(p.afterUs);
            if (listen) return snapshot(can);
            can.down=1; // TWAI намеренно недоступен. Не опрашиваем драйвер.
            return clock();
        },crc);
        if (!sampled) return; // вышли за последний такт
        p.tick=recorder.index()-1;
        // Короткое неудачное чтение не должно сокращать основное окно сравнения.
        const auto target=origin+uint64_t(p.tick)*period+windowUs;
        while (clock()<target) {}
        p.windowEnd=counter.sample(p.windowEndUs);
        rows[count++]=p;
    }

    template<class Crc>
    size_t append(uint8_t* out,size_t n,Crc crc) const {
        std::memmove(out+n,rows,count*sizeof(Pulse));
        n+=count*sizeof(Pulse);
        PulseEnd end{0x31455054,count,uint32_t(listen),0}; // TPE1
        std::memcpy(out+n,&end,sizeof(end)-4);
        n+=sizeof(end)-4;
        const uint32_t sum=crc(out,n);
        std::memcpy(out+n,&sum,4);
        return n+4;
    }
};
}
